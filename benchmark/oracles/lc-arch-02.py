#!/usr/bin/env python3
"""Standalone oracle for lc-arch-02 (source: archeology-hard-1, counterfactual nearest-neighbor on unrounded Age_ky)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    rc_path = Path("data/radiocarbon_database_regional.xlsx")
    clim_path = Path("data/climateMeasurements.xlsx")

    rc_df = pd.read_excel(rc_path, sheet_name=0).dropna(how="all").dropna(axis=1, how="all")
    clim_df = pd.read_excel(clim_path, sheet_name=0, header=0, skiprows=5).dropna(how="all").dropna(axis=1, how="all")

    rc_df["year"] = 1950 - rc_df["date"]
    malta = rc_df[rc_df["Region"] == "Malta"]
    earliest_year = float(malta["year"].min())
    latest_year = float(malta["year"].max())

    k_table = clim_df[["Age_ky", "K"]].dropna().copy()
    k_table["year"] = 1950.0 - k_table["Age_ky"] * 1000.0

    k_earliest = float(k_table.loc[(k_table["year"] - earliest_year).abs().idxmin(), "K"])
    k_latest = float(k_table.loc[(k_table["year"] - latest_year).abs().idxmin(), "K"])

    ans = round((k_earliest + k_latest) / 2.0, 4)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
