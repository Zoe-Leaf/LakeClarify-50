"""Oracle for lc-env-01 (source: environment-easy-1)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    df = pd.read_csv(Path("data/water-body-testing-2013.csv"))
    violations = (df["Violation"].astype(str).str.strip().str.lower() == "yes").sum()
    rate = float(violations) / float(len(df)) * 100.0
    print(json.dumps(round(rate, 3), ensure_ascii=False))


if __name__ == "__main__":
    main()
