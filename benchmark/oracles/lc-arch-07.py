#!/usr/bin/env python3
"""Standalone oracle for lc-arch-07 (source: archeology-easy-11, counterfactual per-country mean latitude first)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    df = pd.read_csv(Path("data/worldcities.csv"))
    capitals = df[df["capital"] == "primary"].dropna(subset=["lat", "country"])
    per_country_lat = capitals.groupby("country")["lat"].mean()
    ans = round(float(per_country_lat.mean()), 4)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
