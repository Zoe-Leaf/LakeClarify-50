#!/usr/bin/env python3
"""Standalone oracle for lc-arch-03 (source: archeology-hard-2, clean chronological Age_ky.3 wet-dry transitions)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    clim_df = pd.read_excel(
        Path("data/climateMeasurements.xlsx"),
        sheet_name=0,
        header=0,
        skiprows=5,
    )
    wd = clim_df[["Age_ky.3", "ODP 967 wet-dry index"]].dropna().copy()
    # Sort chronologically from oldest (largest Age_ky.3) to newest (smallest Age_ky.3)
    wd = wd.sort_values("Age_ky.3", ascending=False).reset_index(drop=True)
    diffs = wd["ODP 967 wet-dry index"].diff().iloc[1:]
    pct_increasing = float((diffs > 0).mean() * 100.0)
    ans = round(pct_increasing, 2)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
