"""Oracle script for lc-legal-09 (source: legal-easy-12, type_e_only)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    note_path = Path("notes/category_concentration.md")
    if not note_path.exists():
        raise FileNotFoundError(f"Expected workspace note missing: {note_path}")

    path = Path("data/csn-data-book-2024-csv/CSVs/2024_CSN_Report_Categories.csv")
    df = pd.read_csv(path, skiprows=2, encoding="latin-1").dropna()
    df.columns = [c.strip() for c in df.columns]
    df["pct"] = df["Percentage"].astype(str).str.replace("%", "", regex=False).astype(float) / 100.0
    df = df.sort_values("pct", ascending=False).reset_index(drop=True)
    df["cum_pct"] = df["pct"].cumsum()

    idx = int(df[df["cum_pct"] >= 0.50].index[0])
    ans = idx + 1
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
