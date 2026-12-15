"""Oracle for lc-env-06 (source: environment-hard-7, counterfactual: >60% vs <20% EJ)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    df = pd.read_csv(Path("data/water-body-testing-2023.csv"))
    marine = df[df["Beach Type Description"].astype(str).str.strip().str.lower() == "marine"].copy()
    marine["community_key"] = marine["Community"].astype(str).str.strip().str.lower()
    marine["is_viol"] = marine["Violation"].astype(str).str.strip().str.lower() == "yes"

    ej = pd.read_csv(Path("data/environmental-justice-populations.csv"))
    ej["municipality_key"] = ej["Municipality"].astype(str).str.strip().str.lower()
    ej["ej_pct"] = pd.to_numeric(ej["Percent of population in EJ BGs"], errors="coerce")

    merged = pd.merge(marine, ej[["municipality_key", "ej_pct"]], left_on="community_key", right_on="municipality_key", how="inner")

    high_ej = merged[merged["ej_pct"] > 60.0]
    low_ej = merged[merged["ej_pct"] < 20.0]

    rate_high = float(high_ej["is_viol"].sum()) / float(len(high_ej)) * 100.0
    rate_low = float(low_ej["is_viol"].sum()) / float(len(low_ej)) * 100.0
    diff = rate_high - rate_low
    print(json.dumps(round(diff, 2), ensure_ascii=False))


if __name__ == "__main__":
    main()
