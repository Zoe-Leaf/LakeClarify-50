"""Oracle for lc-env-02 (source: environment-easy-2, counterfactual: Marine beaches + unweighted yearly mean)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    yearly_rates: dict[int, float] = {}
    for year in range(2002, 2024):
        df = pd.read_csv(Path(f"data/water-body-testing-{year}.csv"))
        marine = df[df["Beach Type Description"].astype(str).str.strip().str.lower() == "marine"]
        violations = (marine["Violation"].astype(str).str.strip().str.lower() == "yes").sum()
        yearly_rates[year] = float(violations) / float(len(marine)) * 100.0

    hist_mean = sum(yearly_rates.values()) / len(yearly_rates)
    above_years = sorted(year for year, rate in yearly_rates.items() if rate > hist_mean)
    print(json.dumps(above_years, ensure_ascii=False))


if __name__ == "__main__":
    main()
