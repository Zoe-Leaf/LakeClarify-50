#!/usr/bin/env python3
"""Standalone oracle for lc-astro-01 (source: astronomy-easy-1, counterfactual RMSE rounded to 2 decimals)."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path


def extract_forecasted_ap(text: str) -> list[int]:
    m = re.search(r"Predicted Ap (\d{2}) Mar-(\d{2}) Mar\s+(\d+)-(\d+)-(\d+)", text)
    if not m:
        raise ValueError("Predicted Ap line not found")
    return [int(x) for x in m.groups()[2:]]


def extract_observed_ap(text: str) -> int:
    m = re.search(r"Observed Ap (\d{2}) Mar\s+(\d+)", text)
    if not m:
        raise ValueError("Observed Ap line not found")
    return int(m.group(2))


def main() -> None:
    base = Path("data/geomag_forecast")
    forecasted = extract_forecasted_ap((base / "0309geomag_forecast.txt").read_text(encoding="utf-8"))
    observed = [
        extract_observed_ap((base / f"031{i}geomag_forecast.txt").read_text(encoding="utf-8"))
        for i in (1, 2, 3)
    ]
    mse = sum((p - o) ** 2 for p, o in zip(forecasted, observed)) / len(forecasted)
    ans = round(math.sqrt(mse), 2)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
