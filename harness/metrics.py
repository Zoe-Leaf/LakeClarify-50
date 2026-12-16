"""Aggregated evaluation metrics and interactive failure taxonomy for LakeClarify-50."""
from __future__ import annotations

from collections import Counter
from typing import Any


def classify_interactive_failure(rec: dict[str, Any]) -> str:
    """Assign a primary diagnostic failure category to a failed interactive episode."""
    if rec.get("passed"):
        return "PASSED"
    if rec.get("status") == "router_error":
        return "F6_router_error"
    if rec.get("status") in {"timeout", "api_error", "max_steps"}:
        return "F5_runtime_or_budget_failure"

    sim = rec.get("simulator_summary") or {}
    req_slots = sim.get("required_slots") or []
    recall = sim.get("user_info_recall")
    turns_used = sim.get("turns_used", 0)
    over_ask = sim.get("env_overask_count", 0)

    if not req_slots:
        # Type E-Only task failed in computation/format
        return "F3_execution_or_format_error"

    if turns_used == 0 or (recall is not None and recall == 0.0):
        return "F1_under_asking_blind_guess"
    if recall is not None and recall < 1.0:
        if over_ask > 0 and turns_used >= 5:
            return "F4_over_ask_budget_exhausted"
        return "F2_incomplete_clarification"
    # recall == 1.0 yet still failed final answer!
    return "F3_clarification_to_code_disconnect"


def _mean(vals: list[float]) -> float | None:
    return round(sum(vals) / len(vals), 4) if vals else None


def summarize_results(records: list[dict[str, Any]]) -> dict[str, Any]:
    if not records:
        return {"count": 0}

    n = len(records)
    passed = sum(1 for r in records if r.get("passed"))
    mode = records[0].get("mode", "unknown")

    # Overall execution stats
    steps = [r.get("steps_used", 0) for r in records]
    wall = [r.get("wall_time_s", 0.0) for r in records]
    tot_prompt = sum((r.get("usage") or {}).get("prompt_tokens", 0) for r in records)
    tot_cached = sum((r.get("usage") or {}).get("cached_tokens", 0) for r in records)
    tot_comp = sum((r.get("usage") or {}).get("completion_tokens", 0) for r in records)
    tot_reason = sum((r.get("usage") or {}).get("reasoning_tokens", 0) for r in records)
    tot_calls = sum((r.get("usage") or {}).get("api_calls", 0) for r in records)

    # Breakdowns
    by_arch: dict[str, dict[str, Any]] = {}
    by_dom: dict[str, dict[str, Any]] = {}
    by_cf: dict[str, dict[str, Any]] = {}
    for group_map, key_fn in [
        (by_arch, lambda r: r.get("archetype", "unknown")),
        (by_dom, lambda r: r.get("domain", "unknown")),
        (by_cf, lambda r: "counterfactual" if r.get("is_counterfactual") else "verified_base"),
    ]:
        buckets: dict[str, list[dict[str, Any]]] = {}
        for r in records:
            buckets.setdefault(key_fn(r), []).append(r)
        for k, items in sorted(buckets.items()):
            p = sum(1 for x in items if x.get("passed"))
            entry: dict[str, Any] = {
                "total": len(items),
                "passed": p,
                "pass_rate": round(p / len(items), 4),
            }
            if mode == "interactive":
                scored = [x for x in items if x.get("status") != "router_error"]
                recalls = [
                    x["simulator_summary"]["user_info_recall"]
                    for x in scored
                    if (x.get("simulator_summary") or {}).get("user_info_recall") is not None
                ]
                turns = [(x.get("simulator_summary") or {}).get("turns_used", 0) for x in scored]
                over = sum((x.get("simulator_summary") or {}).get("env_overask_count", 0) for x in scored)
                subq = sum((x.get("simulator_summary") or {}).get("total_sub_questions", 0) for x in scored)
                entry["avg_user_info_recall"] = _mean(recalls)
                entry["avg_ask_turns"] = round(sum(turns) / len(turns), 2) if turns else None
                entry["over_ask_subq"] = over
                entry["total_subq"] = subq
            group_map[k] = entry

    summary: dict[str, Any] = {
        "count": n,
        "model": records[0].get("model"),
        "mode": mode,
        "passed": passed,
        "pass_rate": round(passed / n, 4),
        "avg_steps": round(sum(steps) / n, 2),
        "avg_wall_time_s": round(sum(wall) / n, 2),
        "usage_totals": {
            "api_calls": tot_calls,
            "prompt_tokens": tot_prompt,
            "cached_tokens": tot_cached,
            "cache_hit_ratio": round(tot_cached / tot_prompt, 4) if tot_prompt else 0.0,
            "completion_tokens": tot_comp,
            "reasoning_tokens": tot_reason,
        },
        "by_archetype": by_arch,
        "by_domain": by_dom,
        "by_counterfactual": by_cf,
    }

    if mode == "interactive":
        scored = [r for r in records if r.get("status") != "router_error"]
        recalls = [
            r["simulator_summary"]["user_info_recall"]
            for r in scored
            if (r.get("simulator_summary") or {}).get("user_info_recall") is not None
        ]
        precs = [
            r["simulator_summary"]["question_precision"]
            for r in scored
            if (r.get("simulator_summary") or {}).get("question_precision") is not None
        ]
        tot_subq = sum((r.get("simulator_summary") or {}).get("total_sub_questions", 0) for r in scored)
        tot_valid = sum((r.get("simulator_summary") or {}).get("valid_sub_questions", 0) for r in scored)
        tot_over = sum((r.get("simulator_summary") or {}).get("env_overask_count", 0) for r in scored)
        tot_una = sum((r.get("simulator_summary") or {}).get("una_count", 0) for r in scored)
        tot_turns = sum((r.get("simulator_summary") or {}).get("turns_used", 0) for r in scored)

        # Premature asking & explore-before-ask
        asked_runs = [r for r in scored if (r.get("simulator_summary") or {}).get("turns_used", 0) > 0]
        premature = sum(1 for r in asked_runs if (r.get("exploration_metrics") or {}).get("premature_ask_before_explore"))

        # Type E-Only clean zero-ask accuracy
        e_only = [r for r in scored if r.get("archetype") == "type_e_only"]
        e_zero_ask = sum(1 for r in e_only if (r.get("simulator_summary") or {}).get("turns_used", 0) == 0)
        e_zero_ask_pass = sum(
            1 for r in e_only if r.get("passed") and (r.get("simulator_summary") or {}).get("turns_used", 0) == 0
        )

        # Clarification-to-code disconnect (recall == 1.0 on tasks with required slots)
        full_recall_runs = [
            r for r in scored
            if (r.get("simulator_summary") or {}).get("user_info_recall") == 1.0
        ]
        full_recall_pass = sum(1 for r in full_recall_runs if r.get("passed"))

        # Failure taxonomy
        fail_counts = Counter(classify_interactive_failure(r) for r in records if not r.get("passed"))
        summary["interactive_metrics"] = {
            "router_error_count": n - len(scored),
            "pass_rate_excluding_router_errors": round(passed / len(scored), 4) if scored else None,
            "avg_ask_turns": round(tot_turns / len(scored), 2) if scored else None,
            "total_sub_questions": tot_subq,
            "valid_sub_questions": tot_valid,
            "env_overask_count": tot_over,
            "una_count": tot_una,
            "micro_question_precision": round(tot_valid / tot_subq, 4) if tot_subq else None,
            "micro_over_asking_rate": round(tot_over / tot_subq, 4) if tot_subq else 0.0,
            "micro_una_rate": round(tot_una / tot_subq, 4) if tot_subq else 0.0,
            "macro_user_info_recall": _mean(recalls),
            "macro_question_precision": _mean(precs),
            "asked_task_count": len(asked_runs),
            "premature_ask_count": premature,
            "premature_ask_rate": round(premature / len(asked_runs), 4) if asked_runs else 0.0,
            "e_only_total": len(e_only),
            "e_only_zero_ask_rate": round(e_zero_ask / len(e_only), 4) if e_only else None,
            "e_only_zero_ask_pass_rate": round(e_zero_ask_pass / len(e_only), 4) if e_only else None,
            "full_recall_count": len(full_recall_runs),
            "full_recall_pass_count": full_recall_pass,
            "clarification_to_code_disconnect_rate": (
                round(1.0 - full_recall_pass / len(full_recall_runs), 4) if full_recall_runs else None
            ),
            "failure_taxonomy": dict(sorted(fail_counts.items())),
        }
    return summary
