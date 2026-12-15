"""One-command data-lake setup for LakeClarify-50 standalone repository.

Clones ONLY the read-only `data/` directory from upstream `mitdbg/Kramabench`
using git sparse-checkout into `./data/kramabench/`, verifying all 6 domain lakes.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET_DATA = ROOT / "data" / "kramabench"
DOMAINS = ["archeology", "astronomy", "biomedical", "environment", "legal", "wildfire"]


def main() -> None:
    if all((TARGET_DATA / d / "input").exists() for d in DOMAINS):
        print(f"[OK] All 6 KramaBench domain data lakes already exist in {TARGET_DATA}")
        return

    tmp_clone = ROOT / "data" / "_kramabench_sparse"
    if tmp_clone.exists():
        shutil.rmtree(tmp_clone)
    tmp_clone.parent.mkdir(parents=True, exist_ok=True)

    print("Cloning data/ from https://github.com/mitdbg/Kramabench (sparse checkout)...")
    subprocess.run(
        ["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse",
         "https://github.com/mitdbg/Kramabench.git", str(tmp_clone)],
        check=True,
    )
    subprocess.run(["git", "-C", str(tmp_clone), "sparse-checkout", "set", "data"], check=True)

    if TARGET_DATA.exists():
        shutil.rmtree(TARGET_DATA)
    shutil.move(str(tmp_clone / "data"), str(TARGET_DATA))
    shutil.rmtree(tmp_clone, ignore_errors=True)

    missing = [d for d in DOMAINS if not (TARGET_DATA / d / "input").exists()]
    if missing:
        print(f"[ERROR] Missing domain directories: {missing}", file=sys.stderr)
        sys.exit(1)
    print(f"[PASS] All 6 KramaBench data lakes ready at {TARGET_DATA}")


if __name__ == "__main__":
    main()
