"""Full CI verification for LakeClarify-50:
1. Schema & anti-leakage static validation across all tasks
2. Empty/dummy answer negative check (must fail)
3. All standalone Oracle scripts execute inside isolated TaskSandbox and pass verify_answer 100%
4. Manifest generation with SHA-256 hashes & distribution summary
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HW3_ROOT = Path(__file__).resolve().parents[1]
if str(HW3_ROOT) not in sys.path:
    sys.path.insert(0, str(HW3_ROOT))

from benchmark.schema import load_all_tasks, TaskSpec
from benchmark.verifier import verify_answer
from harness.sandbox import TaskSandbox
from scripts.paths import find_krama_data_root, find_python_exe


def run_oracle_one(task: TaskSpec, krama_data: Path, py_exe: Path) -> dict:
    oracle_path = HW3_ROOT / task.oracle_script
    if not oracle_path.exists():
        return {"task_id": task.task_id, "ok": False, "reason": f"missing_oracle:{oracle_path}"}

    with tempfile.TemporaryDirectory(prefix=f"lc_ci_{task.task_id}_") as td:
        sb = TaskSandbox(task=task, krama_data_root=krama_data, work_dir=Path(td) / "ws", python_exe=py_exe)
        t0 = time.time()
        try:
            proc = subprocess.run(
                [str(py_exe), "-X", "utf8", str(oracle_path.resolve())],
                cwd=str(sb.work_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=90,
            )
            dt = round(time.time() - t0, 2)
            out = (proc.stdout or "").strip()
            lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
            raw_ans = lines[-1] if lines else ""
            try:
                parsed = json.loads(raw_ans)
            except Exception:
                parsed = raw_ans
            verdict = verify_answer(task, parsed)
            neg_empty = verify_answer(task, "")
            neg_wrong = verify_answer(task, "__IMPOSSIBLE_WRONG_SENTINEL__")
            ok = (
                proc.returncode == 0
                and verdict["passed"]
                and not neg_empty["passed"]
                and not neg_wrong["passed"]
            )
            return {
                "task_id": task.task_id,
                "ok": ok,
                "returncode": proc.returncode,
                "runtime_s": dt,
                "oracle_out": parsed,
                "expected": task.answer,
                "verdict": verdict,
                "stderr": (proc.stderr or "").strip()[-300:],
            }
        finally:
            sb.cleanup()


def main() -> None:
    tasks_dir = HW3_ROOT / "benchmark" / "tasks"
    tasks = load_all_tasks(tasks_dir)
    print(f"Loaded {len(tasks)} tasks from {tasks_dir}")

    # Gate 1: Schema + anti-leakage
    schema_errs: list[str] = []
    seen_ids: set[str] = set()
    for t in tasks:
        if t.task_id in seen_ids:
            schema_errs.append(f"duplicate task_id {t.task_id}")
        seen_ids.add(t.task_id)
        schema_errs.extend(t.validate(root_dir=HW3_ROOT))

    if schema_errs:
        print(f"SCHEMA GATE FAILED ({len(schema_errs)} errors):")
        for e in schema_errs[:30]:
            print("  -", e)
        sys.exit(1)
    print(f"[PASS] Gate 1: Schema & anti-leakage check ({len(tasks)}/{len(tasks)})")

    # Gate 2 & 3: Isolated Oracle execution + negative sanity check
    krama_data = find_krama_data_root()
    py_exe = find_python_exe()

    results = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(run_oracle_one, t, krama_data, py_exe) for t in tasks]
        for fut in as_completed(futs):
            r = fut.result()
            results.append(r)
            mark = "PASS" if r["ok"] else "FAIL"
            print(f"  [{mark}] {r['task_id']:12s} {r.get('runtime_s', 0):5.2f}s | out={r.get('oracle_out')!r} vs exp={r.get('expected')!r}")

    results.sort(key=lambda x: x["task_id"])
    fails = [r for r in results if not r["ok"]]
    out_ci = HW3_ROOT / "results" / "ci_oracle_report.json"
    out_ci.parent.mkdir(parents=True, exist_ok=True)
    out_ci.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    if fails:
        print(f"\nORACLE GATE FAILED ({len(fails)}/{len(tasks)} failed):")
        for f in fails:
            print("  -", f["task_id"], f.get("verdict"), f.get("stderr"))
        sys.exit(1)

    print(f"\n[PASS] Gate 2 & 3: All {len(tasks)}/{len(tasks)} Oracles verified inside isolated TaskSandbox!")

    # Write frozen manifest
    dom_cnt = Counter(t.domain for t in tasks)
    arch_cnt = Counter(t.archetype for t in tasks)
    cf_cnt = sum(1 for t in tasks if t.is_counterfactual)
    manifest = {
        "benchmark_name": "LakeClarify-50",
        "total_tasks": len(tasks),
        "by_domain": dict(sorted(dom_cnt.items())),
        "by_archetype": dict(sorted(arch_cnt.items())),
        "counterfactual_count": cf_cnt,
        "tasks": [
            {
                "task_id": t.task_id,
                "domain": t.domain,
                "source_krama_id": t.source_krama_id,
                "archetype": t.archetype,
                "difficulty": t.difficulty,
                "is_counterfactual": t.is_counterfactual,
                "answer_type": t.answer_type,
                "num_required_slots": sum(1 for s in t.slots if s.required),
                "num_env_slots": sum(1 for s in t.slots if s.slot_type == "ENV_RESOLVABLE"),
                "sha256": hashlib.sha256(json.dumps(t.to_dict(), sort_keys=True).encode("utf-8")).hexdigest()[:16],
            }
            for t in sorted(tasks, key=lambda x: x.task_id)
        ],
    }
    (tasks_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Manifest frozen ->", tasks_dir / "manifest.json")
    print("Summary:", json.dumps({k: v for k, v in manifest.items() if k != "tasks"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
