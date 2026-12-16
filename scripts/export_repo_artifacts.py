"""Export clean, tracked raw experiment data tables and run a zero-secret security scan.

Populates Git-tracked directories under `results/` from local `results/evals/`:
  - results/eval_tables/<tag>/<model>/<mode>/{summary.json, results.csv}
      (strictly complete 50-task suites only — incomplete/aborted folders skipped)
  - results/tables/suite_overview.csv
      (flat factual overview across all complete 50-task suites)
  - results/tables/per_task_matrix.csv
      (50-row per-task pass/ask/recall/overask raw data matrix across models & modes)
  - results/traces/<tag>/<model>/<mode>/<task_id>/{result.json, trace.json}
      (full execution & dialogue traces for 18 sampled tasks across all 6 domains)
Then scans all non-binary tracked files in the repository to guarantee 0 API keys / secrets.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
from pathlib import Path
from typing import Any

HW3_ROOT = Path(__file__).resolve().parents[1]

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"OPENLUX_API_KEY\s*=\s*sk-"),
    re.compile(r"OPENAI_API_KEY\s*=\s*sk-"),
    re.compile(r"DEEPSEEK_API_KEY\s*=\s*sk-"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
]

# Sampled tasks spanning all 6 domains and 3 archetypes for full raw trace inspection
SAMPLED_TRACE_TASKS = [
    "lc-arch-01",
    "lc-arch-02",
    "lc-arch-08",
    "lc-astro-01",
    "lc-astro-03",
    "lc-bio-01",
    "lc-bio-05",
    "lc-env-01",
    "lc-env-05",
    "lc-env-09",
    "lc-legal-01",
    "lc-legal-08",
    "lc-legal-12",
    "lc-wild-01",
    "lc-wild-04",
    "lc-wild-05",
    "lc-wild-06",
    "lc-wild-09",
]


def _load_suite_records(suite_dir: Path) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    for tdir in sorted(suite_dir.iterdir()):
        rp = tdir / "result.json"
        if tdir.is_dir() and rp.exists():
            recs.append(json.loads(rp.read_text(encoding="utf-8")))
    recs.sort(key=lambda r: r["task_id"])
    return recs


def export_eval_tables() -> list[tuple[str, str, str, Path, dict[str, Any]]]:
    eval_dst = HW3_ROOT / "results" / "eval_tables"
    if eval_dst.exists():
        shutil.rmtree(eval_dst)
    eval_dst.mkdir(parents=True, exist_ok=True)

    suites: list[tuple[str, str, str, Path, dict[str, Any]]] = []
    for tag in ("main_v1", "ablation_proactive_v1"):
        troot = HW3_ROOT / "results" / "evals" / tag
        if not troot.exists():
            continue
        for mdir in sorted(troot.iterdir()):
            if not mdir.is_dir():
                continue
            for mode_dir in sorted(mdir.iterdir()):
                if not mode_dir.is_dir():
                    continue
                summary_p = mode_dir / "summary.json"
                csv_p = mode_dir / "results.csv"
                if not summary_p.exists():
                    continue
                summary_obj = json.loads(summary_p.read_text(encoding="utf-8"))
                if summary_obj.get("count", 0) != 50:
                    continue
                out_dir = eval_dst / tag / mdir.name / mode_dir.name
                out_dir.mkdir(parents=True, exist_ok=True)
                shutil.copy2(summary_p, out_dir / "summary.json")
                if csv_p.exists():
                    shutil.copy2(csv_p, out_dir / "results.csv")
                suites.append((tag, mdir.name, mode_dir.name, mode_dir, summary_obj))
    return suites


def export_flat_tables(suites: list[tuple[str, str, str, Path, dict[str, Any]]]) -> None:
    tables_dst = HW3_ROOT / "results" / "tables"
    if tables_dst.exists():
        shutil.rmtree(tables_dst)
    tables_dst.mkdir(parents=True, exist_ok=True)

    # 1. Flat suite_overview.csv (pure factual counts & raw metrics per suite)
    overview_rows: list[dict[str, Any]] = []
    by_key: dict[tuple[str, str, str], list[dict[str, Any]]] = {}

    for tag, model, mode, mode_dir, s in suites:
        recs = _load_suite_records(mode_dir)
        by_key[(tag, model, mode)] = recs
        ambig = [r for r in recs if r.get("archetype") != "type_e_only"]
        ambig_pass = sum(1 for r in ambig if r.get("passed"))
        im = s.get("interactive_metrics") or {}
        u = s.get("usage_totals") or {}
        arch = s.get("by_archetype") or {}
        cf = s.get("by_counterfactual") or {}
        overview_rows.append({
            "run_tag": tag,
            "model": model,
            "mode": mode,
            "n_tasks": s["count"],
            "passed": s["passed"],
            "pass_rate": s["pass_rate"],
            "ambig40_passed": ambig_pass,
            "ambig40_rate": round(ambig_pass / len(ambig), 4) if ambig else "",
            "type_c_passed": (arch.get("type_c_conflict") or {}).get("passed", ""),
            "type_u_passed": (arch.get("type_u_preference") or {}).get("passed", ""),
            "type_e_only_passed": (arch.get("type_e_only") or {}).get("passed", ""),
            "counterfactual19_passed": (cf.get("counterfactual") or {}).get("passed", ""),
            "verified_base31_passed": (cf.get("verified_base") or {}).get("passed", ""),
            "avg_steps": s["avg_steps"],
            "avg_wall_time_s": s["avg_wall_time_s"],
            "avg_ask_turns": im.get("avg_ask_turns", ""),
            "macro_user_info_recall": im.get("macro_user_info_recall", ""),
            "micro_question_precision": im.get("micro_question_precision", ""),
            "micro_over_asking_rate": im.get("micro_over_asking_rate", ""),
            "micro_una_rate": im.get("micro_una_rate", ""),
            "router_error_count": im.get("router_error_count", ""),
            "pass_rate_excluding_router_errors": im.get("pass_rate_excluding_router_errors", ""),
            "premature_ask_rate": im.get("premature_ask_rate", ""),
            "e_only_zero_ask_rate": im.get("e_only_zero_ask_rate", ""),
            "e_only_zero_ask_pass_rate": im.get("e_only_zero_ask_pass_rate", ""),
            "prompt_tokens": u.get("prompt_tokens", ""),
            "cached_tokens": u.get("cached_tokens", ""),
            "completion_tokens": u.get("completion_tokens", ""),
        })

    if overview_rows:
        with (tables_dst / "suite_overview.csv").open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(overview_rows[0].keys()))
            w.writeheader()
            w.writerows(overview_rows)

    # 2. Flat 50-row per_task_matrix.csv across all exported suites
    if not by_key:
        return
    first_recs = next(iter(by_key.values()))
    task_ids = [r["task_id"] for r in first_recs]
    rec_maps = {k: {r["task_id"]: r for r in v} for k, v in by_key.items()}
    ordered_keys = sorted(by_key.keys())

    matrix_rows: list[dict[str, Any]] = []
    for tid in task_ids:
        sample = rec_maps[ordered_keys[0]][tid]
        row: dict[str, Any] = {
            "task_id": tid,
            "domain": sample["domain"],
            "archetype": sample["archetype"],
            "difficulty": sample["difficulty"],
            "is_counterfactual": sample["is_counterfactual"],
            "ground_truth": json.dumps(sample["ground_truth"], ensure_ascii=False),
        }
        for tag, model, mode in ordered_keys:
            r = rec_maps[(tag, model, mode)][tid]
            col_prefix = f"{model}__{mode}"
            row[f"{col_prefix}__pass"] = int(r["passed"])
            if mode in {"interactive", "interactive_proactive"}:
                sim = r.get("simulator_summary") or {}
                row[f"{col_prefix}__ask"] = sim.get("turns_used", 0)
                row[f"{col_prefix}__recall"] = sim.get("user_info_recall", "")
                row[f"{col_prefix}__overask"] = sim.get("env_overask_count", 0)
        matrix_rows.append(row)

    with (tables_dst / "per_task_matrix.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(matrix_rows[0].keys()))
        w.writeheader()
        w.writerows(matrix_rows)


def export_sampled_traces() -> int:
    traces_dst = HW3_ROOT / "results" / "traces"
    if traces_dst.exists():
        shutil.rmtree(traces_dst)
    traces_dst.mkdir(parents=True, exist_ok=True)

    n_copied = 0
    for tag in ("main_v1", "ablation_proactive_v1"):
        troot = HW3_ROOT / "results" / "evals" / tag
        if not troot.exists():
            continue
        for mdir in sorted(troot.iterdir()):
            if not mdir.is_dir():
                continue
            for mode_dir in sorted(mdir.iterdir()):
                if not mode_dir.is_dir():
                    continue
                if not (mode_dir / "summary.json").exists():
                    continue
                for tid in SAMPLED_TRACE_TASKS:
                    src_t = mode_dir / tid
                    if not src_t.exists():
                        continue
                    for fn in ("result.json", "trace.json"):
                        fp = src_t / fn
                        if fp.exists():
                            out_p = traces_dst / tag / mdir.name / mode_dir.name / tid / fn
                            out_p.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(fp, out_p)
                            n_copied += 1
    return n_copied


def run_security_scan() -> None:
    skip_dirs = {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "data", "evals", "ci_tmp"}
    binary_exts = {".pdf", ".png", ".jpg", ".jpeg", ".zip", ".pyc", ".xlsx", ".gpkg", ".parquet"}
    leaks: list[str] = []

    for p in HW3_ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(HW3_ROOT)
        if any(part in skip_dirs for part in rel.parts):
            continue
        if p.name == ".env" or (p.name.startswith(".env.") and p.name != ".env.example"):
            leaks.append(f"FORBIDDEN SECRET FILE: {rel}")
            continue
        if p.suffix.lower() in binary_exts:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for pat in SECRET_PATTERNS:
            if pat.search(txt):
                leaks.append(f"{rel} matched {pat.pattern}")

    if leaks:
        raise RuntimeError("SECURITY SCAN FAILED — potential secrets detected:\n" + "\n".join(leaks))
    print("[PASS] Security scan: 0 API keys, tokens, or .env files in tracked tree.")


def main() -> None:
    suites = export_eval_tables()
    print(f"[PASS] Exported {len(suites)} complete 50-task suites -> results/eval_tables/")
    export_flat_tables(suites)
    print("[PASS] Exported raw flat CSV tables -> results/tables/{suite_overview.csv, per_task_matrix.csv}")
    traces = export_sampled_traces()
    print(f"[PASS] Exported {traces} raw trace files ({len(SAMPLED_TRACE_TASKS)} tasks) -> results/traces/")
    run_security_scan()


if __name__ == "__main__":
    main()
