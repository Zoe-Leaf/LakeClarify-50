#!/usr/bin/env python3
"""Standalone oracle for lc-astro-03 (source: astronomy-easy-3, counterfactual MEDIAN after cleaning 9.99E32 & n/a)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

DENSITY_COL = "Orbit Mean Density (kg/m^3)"


def main() -> None:
    v2_dir = Path("data/STORM-AI/warmup/v2")
    init_df = (
        pd.read_csv(v2_dir / "wu001_to_wu715-initial_states.csv", parse_dates=["Timestamp"])
        .loc[:, ["File ID", "Altitude (km)"]]
        .rename(columns={"File ID": "file_id", "Altitude (km)": "alt_km"})
    )

    midnight = pd.to_datetime("00:00:00").time()
    frames: list[pd.DataFrame] = []
    for fp in sorted((v2_dir / "Sat_Density").glob("swarma-*2015*.csv")):
        df = pd.read_csv(fp, parse_dates=["Timestamp"])
        df = df[(df["Timestamp"].dt.year == 2015) & (df["Timestamp"].dt.time == midnight)].copy()
        if df.empty:
            continue
        vals = pd.to_numeric(df[DENSITY_COL], errors="coerce")
        valid = vals.notna() & (vals < 1e20)
        df = df.loc[valid, ["Timestamp"]].copy()
        if df.empty:
            continue
        df["rho"] = vals.loc[valid].astype(float).values
        df["file_id"] = fp.stem.split("-")[1]
        frames.append(df)

    dens_df = pd.concat(frames, ignore_index=True)
    merged = dens_df.merge(init_df, on="file_id", how="left")
    in_band = merged[merged["alt_km"].between(450, 500)]
    ans = float(in_band["rho"].median())
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
