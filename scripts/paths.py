"""Standalone-friendly path resolution for LakeClarify-50.

Works identically when cloned standalone (`./data/kramabench`, `./.env`) or run inside
the parent `agent-semantic-lab` workspace (`../benchmarks/sources/kramabench/data`, `../.env`).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HW3_ROOT = Path(__file__).resolve().parents[1]


def find_env_file() -> Path:
    candidates = [
        HW3_ROOT / ".env",
        HW3_ROOT.parent / ".env",
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError(
        "No .env file found. Copy .env.example to .env and fill in OPENLUX_API_KEY and OPENLUX_BASE_URL."
    )


def find_krama_data_root() -> Path:
    env_override = os.environ.get("KRAMABENCH_DATA_DIR")
    if env_override:
        p = Path(env_override)
        if p.exists():
            return p
    candidates = [
        HW3_ROOT / "data" / "kramabench",
        HW3_ROOT.parent / "benchmarks" / "sources" / "kramabench" / "data",
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError(
        "KramaBench data directory not found. Run `python scripts/setup_data.py` first "
        "or set KRAMABENCH_DATA_DIR."
    )


def find_python_exe() -> Path:
    candidates = [
        HW3_ROOT / ".venv" / "Scripts" / "python.exe",
        HW3_ROOT / ".venv" / "bin" / "python",
        HW3_ROOT.parent / "envs" / "python" / "hw3-venv" / "Scripts" / "python.exe",
    ]
    for p in candidates:
        if p.exists():
            return p
    return Path(sys.executable)
