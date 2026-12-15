#!/usr/bin/env python3
"""Standalone oracle for lc-arch-01 (source: archeology-easy-3, counterfactual lower bound for 'or' ranks)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def parse_lower_rank(val: object) -> int:
    s = str(val).strip()
    if "or" in s.lower():
        parts = [int(p.strip()) for p in s.lower().split("or")]
        return min(parts)
    return int(s)


def main() -> None:
    df = pd.read_csv(Path("data/roman_cities.csv"))
    greece = df[df["Country"] == "Greece"]
    ranks = greece["Barrington Atlas Rank"].apply(parse_lower_rank)
    ans = round(float(ranks.mean()), 4)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
