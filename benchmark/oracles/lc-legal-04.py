"""Oracle script for lc-legal-04 (source: legal-easy-5)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd


def parse_millions(val: str) -> float:
    s = str(val).strip().replace(",", "").lstrip("$")
    m = re.match(r"^([\d.]+)\s*([MK]?)$", s, re.IGNORECASE)
    if not m:
        raise ValueError(f"Unexpected dollar amount format: {val!r}")
    num = float(m.group(1))
    unit = m.group(2).upper()
    if unit == "M":
        return num
    if unit == "K":
        return num / 1_000.0
    return num / 1_000_000.0


def main() -> None:
    path = Path("data/csn-data-book-2024-csv/CSVs/2024_CSN_Fraud_Reports_by_Payment_Method.csv")
    df = pd.read_csv(path, skiprows=2).dropna()
    df.columns = [c.strip() for c in df.columns]
    df = df[df["Total $ Loss"].astype(str).str.strip().str.startswith("$")].copy()
    total_millions = sum(parse_millions(v) for v in df["Total $ Loss"])
    ans = int(round(total_millions))
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
