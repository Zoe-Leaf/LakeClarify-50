"""Oracle for lc-env-05 (source: environment-easy-5)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    regions = ["Boston", "Chatham", "Amherst", "Ashburnham"]
    best_region = ""
    best_total = -1.0

    for region in regions:
        df = pd.read_csv(Path(f"data/monthly_precipitations_{region.lower()}.csv"))
        row = df[df["Year"].astype(str).str.strip() == "2020"]
        summer_total = float(
            row[["Jun", "Jul", "Aug"]].apply(pd.to_numeric, errors="coerce").sum(axis=1).iloc[0]
        )
        if summer_total > best_total:
            best_total = summer_total
            best_region = region

    print(json.dumps(best_region, ensure_ascii=False))


if __name__ == "__main__":
    main()
