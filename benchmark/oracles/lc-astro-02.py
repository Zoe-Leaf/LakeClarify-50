#!/usr/bin/env python3
"""Standalone oracle for lc-astro-02 (source: astronomy-easy-2, counterfactual ratio of mean densities 2014/2018)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

DENSITY_COL = "Orbit Mean Density (kg/m^3)"


def load_clean_mean(path: Path) -> float:
    df = pd.read_csv(path)
    vals = pd.to_numeric(df[DENSITY_COL], errors="coerce")
    clean = vals[vals.notna() & (vals < 1e20)]
    if clean.empty:
        raise ValueError(f"No valid density values in {path}")
    return float(clean.mean())


def main() -> None:
    base = Path("data/STORM-AI/warmup/v2/Sat_Density")
    mean_2014 = load_clean_mean(base / "swarma-wu016-20140314_to_20140317.csv")
    mean_2018 = load_clean_mean(base / "swarma-wu545-20180718_to_20180721.csv")
    ans = round(mean_2014 / mean_2018, 2)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
