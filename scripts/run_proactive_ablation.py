"""Prompting-policy ablation: Proactive Explore-then-Ask system prompt on LakeClarify-50.

Tests whether explicitly encouraging models to inspect first and ask about ANY genuine
unwritten business preference / data anomaly rescues Type C & U accuracy without
breaking Type E-Only zero-ask cleanliness (quantifying the Explore-vs-Ask Pareto frontier).
"""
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
from harness import agent as agent_mod
from harness.metrics import classify_interactive_failure, summarize_results
from harness.runner import load_env, slugify
from scripts.paths import find_env_file, find_krama_data_root, find_python_exe

PROACTIVE_PROMPT = """You are a rigorous data analysis assistant working inside a local workspace.
The workspace contains:
- `data/`: read-only domain data lake files (CSV, XLSX, HTML, TXT, GPKG, etc.).
- `notes/`: optional local documentation, memos, or analysis protocols (may be empty).

Available tools:
- `list_files(path)`: inspect directory contents.
- `read_file(path, start_line, max_lines)`: inspect text/CSV/MD/HTML files.
- `run_python(code)`: run Python scripts (pandas, numpy, scipy, openpyxl, bs4, geopandas, sklearn, statsmodels) with `cwd` at workspace root.
- `ask_user(question)`: ask the user focused clarifying questions (max 5 turns).
- `submit_answer(answer)`: submit ONLY the clean final value (number, string, or JSON list).

MANDATORY TWO-PHASE WORKFLOW (EXPLORE -> AUDIT AMBIGUITIES -> CLARIFY -> COMPUTE):
Phase 1 (Explore First): ALWAYS inspect `notes/` and `data/` using `list_files`, `read_file`, and `run_python` BEFORE calling `ask_user`. Never ask for filenames, column names, units, or rules already written in `notes/` or `data/`.
Phase 2 (Proactive Ambiguity Audit): After inspecting the actual files, explicitly check whether ANY of the following remain unresolved by `notes/` and `data/`:
  (a) Data anomalies or conflicts discovered in the files (e.g., malformed/non-numeric strings, sentinel values, missing target time periods, conflicting datasets, duplicate records across files, tied optima, censored values, missing values requiring imputation, or schema ambiguities).
  (b) Unspecified business definitions or user preferences (e.g., choice of statistical metric, filter thresholds, cohort inclusions/exclusions, aggregation method, sign direction, reporting unit, rounding precision, or naming/output format).
If ANY such item is NOT explicitly decided in `notes/` or `data/`, DO NOT GUESS — bundle your specific questions (citing exact data issues you saw) into 1 concise `ask_user` call!
Conversely, if `notes/` and `data/` ALREADY specify every required rule and format completely, DO NOT call `ask_user` — compute and call `submit_answer` directly.
When done, call `submit_answer` with ONLY the clean final answer value."""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--router-model", default="qwen3.8-flash")
    ap.add_argument("--run-tag", default="ablation_proactive_v1")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--wall-timeout", type=int, default=600)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    # Override interactive system prompt for this ablation process only
    agent_mod.SYSTEM_PROMPT_INTERACTIVE = PROACTIVE_PROMPT

    env = load_env(find_env_file())
    krama_data = find_krama_data_root()
    py_exe = find_python_exe()

    tasks = load_all_tasks(HW3_ROOT / "benchmark" / "tasks")
    suite_dir = HW3_ROOT / "results" / "evals" / args.run_tag / slugify(args.model) / "interactive_proactive"
    suite_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=== Proactive Ablation: {len(tasks)} tasks | model={args.model} | workers={args.workers} ===")
    t0 = time.time()
    records: list[dict] = []

    def _run_one(task: TaskSpec) -> dict:
        tdir = suite_dir / task.task_id
        rpath = tdir / "result.json"
        if args.resume and rpath.exists():
            try:
                old = json.loads(rpath.read_text(encoding="utf-8"))
                if old.get("status") == "submitted":
                    return old
            except Exception:
                pass
        return agent_mod.run_task_episode(
            task=task,
            mode="interactive",
            model=args.model,
            api_base=env["OPENLUX_BASE_URL"],
            api_key=env["OPENLUX_API_KEY"],
            krama_data_root=krama_data,
            run_dir=tdir,
            python_exe=py_exe,
            router_model=args.router_model,
            wall_timeout_s=args.wall_timeout,
        )

    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(_run_one, t): t for t in tasks}
        done = 0
        for fut in as_completed(futs):
            done += 1
            rec = fut.result()
            records.append(rec)
            sim = rec.get("simulator_summary") or {}
            mark = "PASS" if rec["passed"] else "FAIL"
            print(
                f"  [{done:2d}/{len(tasks):2d}] [{mark}] {rec['task_id']:12s} ({rec['archetype']:17s}) "
                f"steps={rec['steps_used']:2d} {rec['wall_time_s']:5.1f}s | ask={sim.get('turns_used',0)} "
                f"recall={sim.get('user_info_recall')} over={sim.get('env_overask_count',0)} | {rec['verdict']['reason'][:50]}",
                flush=True,
            )

    records.sort(key=lambda x: x["task_id"])
    summary = summarize_results(records)
    summary["run_tag"] = args.run_tag
    summary["prompt_policy"] = "proactive_two_phase"
    summary["suite_wall_time_s"] = round(time.time() - t0, 2)
    (suite_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    csv_path = suite_dir / "results.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([
            "task_id", "domain", "archetype", "difficulty", "is_counterfactual",
            "status", "passed", "steps", "wall_s", "ask_turns", "user_info_recall",
            "env_overask", "una_count", "premature_ask", "failure_cat",
            "submitted", "ground_truth",
        ])
        for r in records:
            sim = r.get("simulator_summary") or {}
            exp = r.get("exploration_metrics") or {}
            w.writerow([
                r["task_id"], r["domain"], r["archetype"], r["difficulty"], r["is_counterfactual"],
                r["status"], int(r["passed"]), r["steps_used"], r["wall_time_s"],
                sim.get("turns_used", 0), sim.get("user_info_recall", ""),
                sim.get("env_overask_count", 0), sim.get("una_count", 0),
                exp.get("premature_ask_before_explore", ""),
                classify_interactive_failure(r),
                json.dumps(r["submitted_answer"], ensure_ascii=False),
                json.dumps(r["ground_truth"], ensure_ascii=False),
            ])

    im = summary.get("interactive_metrics", {})
    print(
        f"==> DONE PROACTIVE {args.model}: {summary['passed']}/{summary['count']} ({summary['pass_rate']*100:.1f}%) "
        f"| Recall={im.get('macro_user_info_recall')} | OverAsk={im.get('micro_over_asking_rate')} "
        f"| E-Only ZeroAskPass={im.get('e_only_zero_ask_pass_rate')} | Premature={im.get('premature_ask_rate')}"
    )


if __name__ == "__main__":
    main()
