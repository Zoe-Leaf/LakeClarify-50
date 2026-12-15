"""Audit all 79 clean deterministic non-binary non-exotic KramaBench reference solutions.

Runs each upstream solution script in a subprocess with cwd=kramabench_root,
captures stdout, runtime, exit code, and compares against upstream workload answer.
Outputs a structured JSON report for principled 50-task selection and upstream bug documentation.
"""
from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HW3_ROOT = Path(__file__).resolve().parents[1]
if str(HW3_ROOT) not in sys.path:
    sys.path.insert(0, str(HW3_ROOT))

from scripts.paths import find_krama_data_root

KRAMA_ROOT = find_krama_data_root().parent
OUT_DIR = HW3_ROOT / "results" / "upstream_audit"
OUT_DIR.mkdir(parents=True, exist_ok=True)

DOMAINS = ["archeology", "astronomy", "biomedical", "environment", "legal", "wildfire"]
DET_TYPES = {"numeric_exact", "string_exact", "list_exact", "numeric_approximate"}
EXOTIC = {"skyfield", "pyatmos", "astropy", "cdflib", "timezonefinder", "geopy"}
BINARY_ANS = {
    "yes", "no", "true", "false", "marine", "freshwater",
    "lightning", "human", "democratic", "republican",
}


def get_imports(py_path: Path) -> set[str]:
    imps: set[str] = set()
    try:
        tree = ast.parse(py_path.read_text(encoding="utf-8", errors="replace"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for n in node.names:
                    imps.add(n.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imps.add(node.module.split(".")[0])
    except Exception:
        pass
    return imps


def check_match(stdout: str, target, answer_type: str) -> tuple[bool, str]:
    lines = [ln.strip() for ln in stdout.strip().splitlines() if ln.strip()]
    if not lines:
        return False, "empty_stdout"
    last = lines[-1]
    if answer_type in {"numeric_exact", "numeric_approximate"}:
        try:
            tval = float(target)
        except Exception:
            return False, f"non_numeric_target:{target}"
        # Try extracting numbers from last line first, then full stdout
        nums = re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", last)
        if not nums:
            nums = re.findall(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?", stdout)
        if not nums:
            return False, f"no_number_in_stdout:{last[:80]}"
        for cand_s in reversed(nums):
            try:
                cval = float(cand_s)
                if tval == 0:
                    if abs(cval) < 1e-6:
                        return True, cand_s
                else:
                    rel = abs(cval - tval) / abs(tval)
                    if rel <= 1e-3 or abs(cval - tval) <= 1e-3:
                        return True, cand_s
            except Exception:
                continue
        return False, f"num_mismatch:last={last[:80]} vs target={target}"
    elif answer_type == "string_exact":
        t_norm = str(target).strip().lower()
        if t_norm in last.lower() or t_norm in stdout.lower():
            return True, last[:80]
        return False, f"str_mismatch:last={last[:80]} vs target={target}"
    elif answer_type == "list_exact":
        try:
            tlist = target if isinstance(target, list) else ast.literal_eval(str(target))
        except Exception:
            return False, f"bad_target_list:{target}"
        norm_out = stdout.lower()
        hits = sum(1 for item in tlist if str(item).strip().lower() in norm_out)
        if hits == len(tlist):
            return True, last[:100]
        return False, f"list_partial:{hits}/{len(tlist)} last={last[:80]}"
    return False, f"unknown_type:{answer_type}"


def run_one(item: dict) -> dict:
    dom = item["domain"]
    tid = item["id"]
    sp = KRAMA_ROOT / "solutions" / dom / f"{tid}.py"
    if not sp.exists():
        return {**item, "status": "missing_solution", "matched": False}
    t0 = time.time()
    try:
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", str(sp)],
            cwd=str(KRAMA_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )
        dt = round(time.time() - t0, 2)
        matched, note = check_match(proc.stdout, item["answer"], item["answer_type"])
        return {
            "id": tid,
            "domain": dom,
            "answer_type": item["answer_type"],
            "answer": item["answer"],
            "returncode": proc.returncode,
            "runtime_s": dt,
            "matched": proc.returncode == 0 and matched,
            "match_note": note,
            "stdout_tail": proc.stdout.strip()[-300:],
            "stderr_tail": proc.stderr.strip()[-300:],
            "data_sources": item.get("data_sources", []),
            "query": item["query"],
        }
    except subprocess.TimeoutExpired:
        return {
            "id": tid,
            "domain": dom,
            "answer_type": item["answer_type"],
            "answer": item["answer"],
            "returncode": -1,
            "runtime_s": 90.0,
            "matched": False,
            "match_note": "timeout_90s",
            "stdout_tail": "",
            "stderr_tail": "TimeoutExpired",
            "data_sources": item.get("data_sources", []),
            "query": item["query"],
        }


def main() -> None:
    candidates = []
    for dom in DOMAINS:
        tasks = json.loads((KRAMA_ROOT / "workload" / f"{dom}.json").read_text(encoding="utf-8"))
        for t in tasks:
            if t.get("answer_type") not in DET_TYPES:
                continue
            if str(t["answer"]).strip().lower() in BINARY_ANS:
                continue
            sp = KRAMA_ROOT / "solutions" / dom / f"{t['id']}.py"
            if sp.exists() and (get_imports(sp) & EXOTIC):
                continue
            candidates.append({**t, "domain": dom})

    print(f"Auditing {len(candidates)} candidate KramaBench reference solutions...")
    results = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(run_one, c) for c in candidates]
        for fut in as_completed(futs):
            r = fut.result()
            results.append(r)
            mark = "PASS" if r["matched"] else "FAIL"
            print(f"  [{mark}] {r['id']:22s} rc={r['returncode']:2d} {r['runtime_s']:5.1f}s | {r['match_note'][:70]}")

    results.sort(key=lambda x: (x["domain"], x["id"]))
    out_json = OUT_DIR / "audit_79.json"
    out_json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    by_dom = {}
    for r in results:
        d = by_dom.setdefault(r["domain"], {"total": 0, "matched": 0, "failed": []})
        d["total"] += 1
        if r["matched"]:
            d["matched"] += 1
        else:
            d["failed"].append((r["id"], r["returncode"], r["match_note"]))

    print("\n=== SUMMARY ===")
    tot_m = sum(v["matched"] for v in by_dom.values())
    for dom, v in by_dom.items():
        print(f"  {dom:12s}: {v['matched']:2d}/{v['total']:2d} matched | failed={len(v['failed'])}")
        for fid, rc, note in v["failed"]:
            print(f"      FAIL {fid} (rc={rc}): {note}")
    print(f"  TOTAL MATCHED: {tot_m}/{len(results)}")
    print(f"Saved detailed audit to {out_json}")


if __name__ == "__main__":
    main()
