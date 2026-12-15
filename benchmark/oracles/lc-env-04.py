"""Oracle for lc-env-04 (source: environment-easy-4, counterfactual: pooled 2019-2023 rounded to 2 decimals)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    frames = []
    for year in range(2019, 2024):
        df = pd.read_csv(Path(f"data/water-body-testing-{year}.csv"))
        mask = (
            df["Community"].astype(str).str.strip().str.lower().eq("quincy")
            & df["Beach Name"].astype(str).str.contains("wollaston", case=False, na=False)
        )
        frames.append(df.loc[mask, ["Violation"]])

    pooled = pd.concat(frames, ignore_index=True)
    violations = (pooled["Violation"].astype(str).str.strip().str.lower() == "yes").sum()
    compliant = len(pooled) - int(violations)
    pct_met = (float(compliant) / float(len(pooled))) * 100.0
    print(json.dumps(round(pct_met, 2), ensure_ascii=False))


if __name__ == "__main__":
    main()
