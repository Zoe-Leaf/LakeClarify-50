#!/usr/bin/env python3
"""Standalone oracle for lc-arch-06 (source: archeology-hard-7, counterfactual pop>250k & Euclidean dist<0.15 deg)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from scipy.spatial import cKDTree


def main() -> None:
    roman_df = pd.read_csv(Path("data/roman_cities.csv"))
    world_df = pd.read_csv(Path("data/worldcities.csv"))

    roman_coords = roman_df[["Longitude (X)", "Latitude (Y)"]].dropna().values
    large_modern = world_df[world_df["population"] > 250000].dropna(subset=["lng", "lat"])
    modern_coords = large_modern[["lng", "lat"]].values

    tree = cKDTree(roman_coords)
    dists, _ = tree.query(modern_coords, k=1)
    ans = int((dists < 0.15).sum())
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
