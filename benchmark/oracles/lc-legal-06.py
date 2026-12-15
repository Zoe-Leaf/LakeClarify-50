"""Oracle script for lc-legal-06 (source: legal-hard-7)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    path = Path("data/csn-data-book-2024-csv/CSVs/2024_CSN_Top_Three_Identity_Theft_Reports_by_Year.csv")
    df = pd.read_csv(path, skiprows=2).dropna()
    df.columns = [c.strip() for c in df.columns]
    # Note: In the raw CSV, 'Theft Type' holds the integer year and 'Year' holds the theft category.
    df["actual_year"] = df["Theft Type"].astype(int)
    df["actual_type"] = df["Year"].astype(str).str.strip()
    df["# of Reports"] = (
        df["# of Reports"].astype(str).str.replace(",", "", regex=False).astype(int)
    )

    piv = df[df["actual_year"].isin([2020, 2024])].pivot_table(
        index="actual_type", columns="actual_year", values="# of Reports"
    ).dropna()
    piv["rel_growth"] = (piv[2024] - piv[2020]) / piv[2020]
    ans = str(piv["rel_growth"].idxmax())
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
