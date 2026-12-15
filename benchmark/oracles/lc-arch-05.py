#!/usr/bin/env python3
"""Standalone oracle for lc-arch-05 (source: archeology-hard-5, max Al in closest rounded climate year)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    rc_df = pd.read_excel(
        Path("data/radiocarbon_database_regional.xlsx"),
        sheet_name=0,
    ).dropna(how="all").dropna(axis=1, how="all")

    clim_df = pd.read_excel(
        Path("data/climateMeasurements.xlsx"),
        sheet_name=0,
        header=0,
        skiprows=5,
    ).dropna(how="all").dropna(axis=1, how="all")

    neo_hs = rc_df[(rc_df["Species"] == "Homo sapiens") & (rc_df["Culture"] == "Neolithic")].copy()
    neo_hs["year"] = 1950 - neo_hs["date"]

    max_lat = neo_hs["Latitude"].max()
    most_north = neo_hs[neo_hs["Latitude"] == max_lat]
    target_year = float(most_north["year"].max())

    clim_df["year"] = 1950.0 - clim_df["Age_ky.1"].round(0) * 1000.0
    valid_clim = clim_df.dropna(subset=["year", "Al"])
    diffs = np.abs(valid_clim["year"] - target_year)
    closest_rows = valid_clim[diffs == diffs.min()]

    ans = round(float(closest_rows["Al"].max()), 4)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
