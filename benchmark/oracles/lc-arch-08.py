#!/usr/bin/env python3
"""Standalone oracle for lc-arch-08 (source: archeology-easy-6, Type E-only with notes/geo_conventions.md)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    note_path = Path("notes/geo_conventions.md")
    if not note_path.exists():
        raise FileNotFoundError(f"Expected workspace convention note missing: {note_path}")

    df = pd.read_csv(Path("data/worldcities.csv"))
    sw = df[(df["lat"] < 0) & (df["lng"] < 0)].dropna(subset=["population"])
    top_row = sw.loc[sw["population"].idxmax()]
    ans = str(top_row["city"])
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
