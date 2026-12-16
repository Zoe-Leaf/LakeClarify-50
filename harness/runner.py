"""Concurrent benchmark runner for LakeClarify-50 (No-Ask / Interactive / Full-Spec)."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HW3_ROOT = Path(__file__).resolve().parents[1]
if str(HW3_ROOT) not in sys.path:
    sys.path.insert(0, str(HW3_ROOT))

from benchmark.schema import load_all_tasks, TaskSpec
from benchmark.verifier import verify_answer
from harness.agent import run_task_episode
from harness.metrics import summarize_results, classify_interactive_failure
from scripts.paths import find_env_file, find_krama_data_root, find_python_exe


def load_env(env_path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and "=" in s:
            k, v = s.split("=", 1)
            env[k.strip()] = v.strip()
    return env


def slugify(name: str) -> str:
    return "".join(c if c.isalnum() or c in "._-" else "_" for c in name)


def resume_result(task: TaskSpec, result_path: Path, wall_timeout_s: int) -> dict | None:
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None

    if not isinstance(result, dict) or result.get("status") != "submitted":
        return None
    if result.get("task_id") != task.task_id or result.get("ground_truth") != task.answer:
        return None
    elapsed = result.get("wall_time_s")
    if not isinstance(elapsed, (int, float)) or elapsed > wall_timeout_s:
        return None

    sim = result.get("simulator_summary") or {}
    for turn in sim.get("turns", []):
        for action in turn["routed_actions"]:
            reason = action["reason"]
            if reason.startswith("router_error:") or reason == "empty_routing":
                return None

    verdict = verify_answer(task, result.get("submitted_answer"))
    if verdict != result.get("verdict") or verdict["passed"] != result.get("passed"):
        result["verdict"] = verdict
        result["passed"] = verdict["passed"]
        updated_path = result_path.with_suffix(".rescored")
        updated_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        updated_path.replace(result_path)
    return result


def run_suite(
    tasks: list[TaskSpec],
    mode: str,
    model: str,
    router_model: str,
    run_tag: str,
    workers: int,
    resume: bool,
    max_steps: int,
    wall_timeout_s: int,
) -> dict:
    env = load_env(find_env_file())
    api_base = env["OPENLUX_BASE_URL"]
    api_key = env["OPENLUX_API_KEY"]
    krama_data = find_krama_data_root()
    py_exe = find_python_exe()

    suite_dir = HW3_ROOT / "results" / "evals" / run_tag / slugify(model) / mode
    suite_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=== Running {len(tasks)} tasks | tag={run_tag} | model={model} | mode={mode} | workers={workers} ===")
    t0 = time.time()
    records: list[dict] = []

    def _run_one(task: TaskSpec) -> dict:
        tdir = suite_dir / task.task_id
        if resume:
            old = resume_result(task, tdir / "result.json", wall_timeout_s)
            if old is not None:
                return old
        return run_task_episode(
            task=task,
            mode=mode,
            model=model,
            api_base=api_base,
            api_key=api_key,
            krama_data_root=krama_data,
            run_dir=tdir,
            python_exe=py_exe,
            router_model=router_model,
            max_steps=max_steps,
            wall_timeout_s=wall_timeout_s,
        )

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(_run_one, t): t for t in tasks}
        done = 0
        for fut in as_completed(futs):
            done += 1
            rec = fut.result()
            records.append(rec)
            sim = rec.get("simulator_summary") or {}
            extra = ""
            if mode == "interactive":
                extra = (
                    f" | ask={sim.get('turns_used',0)} recall={sim.get('user_info_recall')} "
                    f"over={sim.get('env_overask_count',0)}"
                )
            mark = "PASS" if rec["passed"] else "FAIL"
            print(
                f"  [{done:2d}/{len(tasks):2d}] [{mark}] {rec['task_id']:12s} ({rec['archetype']:17s}) "
                f"steps={rec['steps_used']:2d} {rec['wall_time_s']:5.1f}s{extra} | {rec['verdict']['reason'][:55]}",
                flush=True,
            )

    records.sort(key=lambda x: x["task_id"])
    summary = summarize_results(records)
    summary["run_tag"] = run_tag
    summary["suite_wall_time_s"] = round(time.time() - t0, 2)

    (suite_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Write flat CSV
    csv_path = suite_dir / "results.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([
            "task_id", "domain", "archetype", "difficulty", "is_counterfactual",
            "status", "passed", "steps", "wall_s", "ask_turns", "user_info_recall",
            "env_overask", "una_count", "premature_ask", "failure_cat",
            "submitted", "ground_truth", "prompt_tokens", "cached_tokens", "completion_tokens",
        ])
        for r in records:
            sim = r.get("simulator_summary") or {}
            exp = r.get("exploration_metrics") or {}
            u = r.get("usage") or {}
            w.writerow([
                r["task_id"], r["domain"], r["archetype"], r["difficulty"], r["is_counterfactual"],
                r["status"], int(r["passed"]), r["steps_used"], r["wall_time_s"],
                sim.get("turns_used", ""), sim.get("user_info_recall", ""),
                sim.get("env_overask_count", ""), sim.get("una_count", ""),
                exp.get("premature_ask_before_explore", ""),
                classify_interactive_failure(r) if mode == "interactive" else ("PASSED" if r["passed"] else r["verdict"]["reason"]),
                json.dumps(r["submitted_answer"], ensure_ascii=False),
                json.dumps(r["ground_truth"], ensure_ascii=False),
                u.get("prompt_tokens", 0), u.get("cached_tokens", 0), u.get("completion_tokens", 0),
            ])

    print(
        f"==> DONE {model} [{mode}]: {summary['passed']}/{summary['count']} "
        f"({summary['pass_rate']*100:.1f}%) in {summary['suite_wall_time_s']}s"
    )
    if mode == "interactive":
        im = summary.get("interactive_metrics", {})
        print(
            f"    Recall={im.get('macro_user_info_recall')} | OverAsk={im.get('micro_over_asking_rate')} "
            f"| E-Only ZeroAskPass={im.get('e_only_zero_ask_pass_rate')} "
            f"| PrematureAsk={im.get('premature_ask_rate')} | Fails={im.get('failure_taxonomy')}"
        )
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["no_ask", "interactive", "full_spec", "all"])
    ap.add_argument("--model", required=True)
    ap.add_argument("--router-model", default="qwen3.8-flash")
    ap.add_argument("--run-tag", default="v1")
    ap.add_argument("--tasks", default="all", help="'all', 'pilot', or comma-separated task_ids")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--max-steps", type=int, default=25)
    ap.add_argument("--wall-timeout", type=int, default=600)
    args = ap.parse_args()

    all_tasks = load_all_tasks(HW3_ROOT / "benchmark" / "tasks")
    if args.tasks == "all":
        selected = all_tasks
    elif args.tasks == "pilot":
        # Pick 12 balanced pilot tasks (2 per domain across archetypes)
        by_dom: dict[str, list[TaskSpec]] = {}
        for t in all_tasks:
            by_dom.setdefault(t.domain, []).append(t)
        selected = []
        for dom in sorted(by_dom):
            selected.extend(by_dom[dom][:2])
    else:
        wanted = {x.strip() for x in args.tasks.split(",") if x.strip()}
        selected = [t for t in all_tasks if t.task_id in wanted]

    if not selected:
        raise SystemExit("No tasks matched selection!")

    modes = ["no_ask", "interactive", "full_spec"] if args.mode == "all" else [args.mode]
    for m in modes:
        run_suite(
            tasks=selected,
            mode=m,
            model=args.model,
            router_model=args.router_model,
            run_tag=args.run_tag,
            workers=args.workers,
            resume=args.resume,
            max_steps=args.max_steps,
            wall_timeout_s=args.wall_timeout,
        )


if __name__ == "__main__":
    main()
