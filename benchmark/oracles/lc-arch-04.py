#!/usr/bin/env python3
"""Standalone oracle for lc-arch-04 (source: archeology-easy-4, counterfactual tie-break by MAX wet-dry index)."""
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
    ).dropna(axis=1, how="all")

    min_dust = clim_df["ODP 967 Dust proxy"].min()
    tied = clim_df[clim_df["ODP 967 Dust proxy"] == min_dust]
    chosen = tied[tied["ODP 967 wet-dry index"] == tied["ODP 967 wet-dry index"].max()]
    ans = round(float(chosen["Ca"].iloc[0]), 4)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
