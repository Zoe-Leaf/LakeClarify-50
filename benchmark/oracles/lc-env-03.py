"""Oracle for lc-env-03 (source: environment-easy-3)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def _beach_rates(csv_path: Path) -> pd.Series:
    df = pd.read_csv(csv_path)
    df["beach_id"] = (
        df["Community Code"].astype(str).str.strip()
        + "|"
        + df["County Code"].astype(str).str.strip()
        + "|"
        + df["Beach Name"].astype(str).str.strip().str.lower()
    )
    df["is_viol"] = df["Violation"].astype(str).str.strip().str.lower() == "yes"
    agg = df.groupby("beach_id")["is_viol"].agg(["size", "sum"])
    return (agg["sum"] / agg["size"]) * 100.0


def main() -> None:
    r2012 = _beach_rates(Path("data/water-body-testing-2012.csv"))
    r2013 = _beach_rates(Path("data/water-body-testing-2013.csv"))
    comp = pd.concat([r2012.rename("r2012"), r2013.rename("r2013")], axis=1, join="inner")
    count = int((comp["r2013"] > comp["r2012"]).sum())
    print(json.dumps(count, ensure_ascii=False))


if __name__ == "__main__":
    main()
