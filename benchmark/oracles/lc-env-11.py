"""Oracle for lc-env-11 (source: environment-hard-17)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    rain = pd.read_csv(Path("data/monthly_precipitations_chatham.csv"))
    rain = rain[rain["Year"].astype(str).str.strip().str.match(r"^\d{4}$")].copy()
    summer_cols = ["Jun", "Jul", "Aug"]
    for col in summer_cols:
        rain[col] = pd.to_numeric(rain[col], errors="coerce")
        rain[col] = rain[col].fillna(rain[col].median())

    rain["summer_total"] = rain[summer_cols].sum(axis=1)
    wettest_year = int(rain.loc[rain["summer_total"].idxmax(), "Year"])

    testing = pd.read_csv(Path(f"data/water-body-testing-{wettest_year}.csv"))
    bucks = testing[
        testing["Community"].astype(str).str.strip().str.lower().eq("chatham")
        & testing["Beach Name"].astype(str).str.strip().str.lower().eq("bucks creek")
    ]
    violations = (bucks["Violation"].astype(str).str.strip().str.lower() == "yes").sum()
    rate = float(violations) / float(len(bucks)) * 100.0
    print(json.dumps(round(rate, 2), ensure_ascii=False))


if __name__ == "__main__":
    main()
