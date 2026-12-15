"""Oracle for lc-env-10 (source: environment-hard-15)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    yearly_rates: list[pd.Series] = []
    for year in range(2020, 2024):
        df = pd.read_csv(Path(f"data/water-body-testing-{year}.csv"))
        fresh = df[df["Beach Type Description"].astype(str).str.strip().str.lower() == "fresh"].copy()
        fresh["beach_key"] = fresh["Beach Name"].astype(str).str.strip()
        fresh["is_viol"] = fresh["Violation"].astype(str).str.strip().str.lower() == "yes"
        agg = fresh.groupby("beach_key")["is_viol"].agg(["size", "sum"])
        yearly_rates.append((agg["sum"] / agg["size"]).rename(f"rate_{year}"))

    joined = pd.concat(yearly_rates, axis=1, join="inner")
    joined["avg_rate"] = joined.mean(axis=1)
    top_beach = str(joined["avg_rate"].idxmax())
    print(json.dumps(top_beach, ensure_ascii=False))


if __name__ == "__main__":
    main()
