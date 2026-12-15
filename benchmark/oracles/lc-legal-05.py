"""Oracle script for lc-legal-05 (source: legal-hard-6, counterfactual: 2024/2021)."""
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
    df["actual_type"] = df["Year"].astype(str).str.strip().str.lower()
    df["# of Reports"] = (
        df["# of Reports"].astype(str).str.replace(",", "", regex=False).astype(int)
    )

    cc_2021 = int(df.loc[(df["actual_year"] == 2021) & (df["actual_type"] == "credit card"), "# of Reports"].iloc[0])
    cc_2024 = int(df.loc[(df["actual_year"] == 2024) & (df["actual_type"] == "credit card"), "# of Reports"].iloc[0])
    ans = round(cc_2024 / cc_2021, 4)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
