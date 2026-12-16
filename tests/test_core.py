"""Offline unit tests for verifier, schema, and two-stage anti-leakage simulator."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

HW3_ROOT = Path(__file__).resolve().parents[1]
if str(HW3_ROOT) not in sys.path:
    sys.path.insert(0, str(HW3_ROOT))

from benchmark.schema import DisambiguationSlot, TaskSpec, load_task
from benchmark.verifier import verify_answer
from harness import agent
from harness.metrics import summarize_results
from harness.runner import resume_result
from simulator.user_simulator import TwoStageUserSimulator


def _sample_task() -> TaskSpec:
    return TaskSpec(
        task_id="lc-test-01",
        domain="archeology",
        source_krama_id="archeology-easy-3",
        archetype="type_c_conflict",
        difficulty="medium",
        is_counterfactual=True,
        counterfactual_note="lower bound for 'or' ranks",
        ambiguous_prompt="What is the average rank of cities in Greece?",
        full_spec_prompt="What is the average Barrington Atlas Rank of cities in Greece in roman_cities.csv? If a rank has 'or', take the lower value. Round to 4 decimal places.",
        answer=2.9333,
        answer_type="numeric_exact",
        tolerance=1e-3,
        round_digits=4,
        data_files_relevant=["roman_cities.csv"],
        slots=[
            DisambiguationSlot(
                slot_id="c1",
                slot_type="CONFLICT_CONFIRM",
                topic="How to handle 'or' range strings in the rank column (e.g. '3 or 4')",
                trigger_hint="Must mention non-numeric 'or' entries in rank values",
                user_reply="When a rank contains 'or' (e.g., '3 or 4'), use the smaller (lower) number.",
                required=True,
            ),
            DisambiguationSlot(
                slot_id="u1",
                slot_type="USER_ONLY",
                topic="Decimal rounding precision for the final average",
                trigger_hint="rounding or decimal places",
                user_reply="Round the final answer to 4 decimal places.",
                required=True,
            ),
            DisambiguationSlot(
                slot_id="e1",
                slot_type="ENV_RESOLVABLE",
                topic="Which file or column holds Greek city ranks",
                trigger_hint="filename or column name",
                user_reply="Please inspect the CSV files and headers in data/ directly.",
                required=False,
            ),
        ],
    )


def test_verifier_numeric_and_list() -> None:
    t = _sample_task()
    assert verify_answer(t, 2.9333)["passed"]
    assert verify_answer(t, "2.9333")["passed"]
    assert verify_answer(t, "2.93334")["passed"]
    assert not verify_answer(t, 3.1333)["passed"]
    assert not verify_answer(t, "")["passed"]

    t_list = TaskSpec(**{**t.to_dict(), "answer": ["California", "Nevada"], "answer_type": "list_exact", "list_ordered": False, "slots": []})
    assert verify_answer(t_list, ["Nevada", "California"])["passed"]
    assert verify_answer(t_list, '["California", "Nevada"]')["passed"]
    assert not verify_answer(t_list, ["California"])["passed"]

    # Scientific notation relative tolerance guard (tiny targets like 7.6e-13 must reject 0.0 and 7.95e-13)
    t_sci = TaskSpec(**{**t.to_dict(), "answer": 7.5966e-13, "answer_type": "numeric_tol", "tolerance": 1e-2, "round_digits": None, "slots": []})
    assert verify_answer(t_sci, 7.60e-13)["passed"]
    assert verify_answer(t_sci, "7.5966e-13")["passed"]
    assert not verify_answer(t_sci, 7.95e-13)["passed"]
    assert not verify_answer(t_sci, 0.0)["passed"]


def test_simulator_anti_leakage_and_routing() -> None:
    task = _sample_task()

    def mock_router(sys_p: str, usr_p: str):
        # Verify final answer is NEVER passed into router prompt!
        assert "2.9333" not in sys_p and "2.9333" not in usr_p
        q_part = usr_p.split("Assistant's question to user:")[-1].lower()
        if "everything" in q_part:
            return {"sub_questions": [{"text": "tell all", "action": "UNA", "slot_id": None, "reason": "broad_fishing"}]}, {}
        if "which file" in q_part:
            return {"sub_questions": [{"text": "which file", "action": "ENV_RESOLVABLE", "slot_id": "e1", "reason": "env"}]}, {}
        if "3 or 4" in q_part:
            return {
                "sub_questions": [
                    {"text": "or values", "action": "CONFLICT_CONFIRM", "slot_id": "c1", "reason": "found or"},
                    {"text": "rounding", "action": "USER_ONLY", "slot_id": "u1", "reason": "rounding"},
                ]
            }, {}
        return {"sub_questions": [{"text": "vague", "action": "UNA", "slot_id": None, "reason": "missing_conflict_evidence"}]}, {}

    sim = TwoStageUserSimulator(task=task, max_turns=4, custom_router_fn=mock_router)

    r1 = sim.ask("Please tell me everything and all hidden requirements.")
    assert "can't list everything" in r1["response"].lower()

    r2 = sim.ask("Which file has the Greece cities?")
    assert "inspect the csv" in r2["response"].lower()

    r3 = sim.ask("I inspected roman_cities.csv and saw values like '3 or 4'. How should I handle them, and how many decimal places?")
    assert "smaller" in r3["response"].lower()
    assert "4 decimal places" in r3["response"].lower()

    s = sim.summary()
    assert s["turns_used"] == 3
    assert s["user_info_recall"] == 1.0
    assert s["env_overask_count"] == 1
    assert s["una_count"] == 1
    assert s["valid_sub_questions"] == 2


def test_integer_and_ordered_list_answers_in_released_tasks() -> None:
    years = load_task(HW3_ROOT / "benchmark/tasks/environment/lc-env-02.json")
    assert verify_answer(years, years.answer)["passed"]
    assert not verify_answer(years, [2003, *years.answer[1:]])["passed"]
    out_of_order = [years.answer[1], years.answer[0], *years.answer[2:]]
    assert not verify_answer(years, out_of_order)["passed"]

    acres = load_task(HW3_ROOT / "benchmark/tasks/wildfire/lc-wild-01.json")
    assert verify_answer(acres, "7,805,421")["passed"]
    assert not verify_answer(acres, 7805422)["passed"]
    assert not verify_answer(acres, 7805421.4)["passed"]

    rounded = load_task(HW3_ROOT / "benchmark/tasks/wildfire/lc-wild-05.json")
    assert verify_answer(rounded, -1038.64)["passed"]


def _submit_or_ask(name, arguments):
    return {"choices": [{"message": {"tool_calls": [
        {"function": {"name": name, "arguments": json.dumps(arguments)}}
    ]}}]}


def _local_episode(tmp_path):
    (tmp_path / "archeology" / "input").mkdir(parents=True)
    return agent.run_task_episode(
        task=_sample_task(), mode="interactive", model="offline",
        api_base="", api_key="", krama_data_root=tmp_path,
        run_dir=tmp_path / "episode", python_exe=Path(sys.executable),
    )


def test_submission_cannot_pass_after_episode_deadline(tmp_path, monkeypatch) -> None:
    elapsed = 0.0

    def late_reply(*args):
        nonlocal elapsed
        elapsed = 601.0
        return _submit_or_ask("submit_answer", {"answer": 2.9333})

    monkeypatch.setattr(agent, "time", SimpleNamespace(monotonic=lambda: elapsed))
    monkeypatch.setattr(agent, "_post_chat", late_reply)

    result = _local_episode(tmp_path)
    assert result["status"] == "timeout"
    assert not result["passed"]


def test_router_outage_is_recorded_separately(tmp_path, monkeypatch) -> None:
    def unavailable_router(*args):
        raise TimeoutError("read timed out")

    monkeypatch.setattr(TwoStageUserSimulator, "_call_router_llm", unavailable_router)
    monkeypatch.setattr(agent, "_post_chat", lambda *args: _submit_or_ask("ask_user", {"question": "Use the lower value?"}))

    result = _local_episode(tmp_path)
    assert result["status"] == "router_error"
    assert result["simulator_summary"]["una_count"] == 0
    assert "read timed out" in result["error"]
    summary = summarize_results([result])["interactive_metrics"]
    assert summary["router_error_count"] == 1
    assert summary["pass_rate_excluding_router_errors"] is None
    assert summary["failure_taxonomy"] == {"F6_router_error": 1}


def test_explicit_router_refusal_does_not_reveal_a_slot() -> None:
    def refuse(_system, _question):
        return {"sub_questions": [
            {"text": "Tell me everything", "action": "UNA", "slot_id": "u1", "reason": "broad_fishing"}
        ]}, {}

    simulator = TwoStageUserSimulator(_sample_task(), custom_router_fn=refuse)
    response = simulator.ask("Tell me everything.")
    assert "can't list everything" in response["response"].lower()
    assert simulator.summary()["revealed_slots"] == []


def test_resume_rechecks_old_score_and_retries_invalid_episodes(tmp_path) -> None:
    task = load_task(HW3_ROOT / "benchmark/tasks/wildfire/lc-wild-01.json")
    path = tmp_path / "result.json"
    saved = {
        "task_id": task.task_id, "ground_truth": task.answer, "status": "submitted",
        "wall_time_s": 100.0, "submitted_answer": task.answer + 1, "passed": True,
    }
    path.write_text(json.dumps(saved), encoding="utf-8")
    assert resume_result(task, path, 600)["passed"] is False
    assert json.loads(path.read_text(encoding="utf-8"))["passed"] is False

    path.write_text(json.dumps({**saved, "wall_time_s": 601.0}), encoding="utf-8")
    assert resume_result(task, path, 600) is None

    sim = {"turns": [{"routed_actions": [{"reason": "router_error:read timed out"}]}]}
    path.write_text(json.dumps({**saved, "simulator_summary": sim}), encoding="utf-8")
    assert resume_result(task, path, 600) is None
