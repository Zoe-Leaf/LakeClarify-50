"""Oracle script for lc-legal-02 (source: legal-easy-3, counterfactual: Fraud ratio 2024/2001)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    path = Path("data/csn-data-book-2024-csv/CSVs/2024_CSN_Number_of_Reports_by_Type.csv")
    df = pd.read_csv(path, skiprows=2).dropna()
    df.columns = [c.strip() for c in df.columns]
    df["Year"] = df["Year"].astype(int)
    df["Fraud"] = df["Fraud"].astype(str).str.replace(",", "", regex=False).astype(int)

    fraud_2001 = int(df.loc[df["Year"] == 2001, "Fraud"].iloc[0])
    fraud_2024 = int(df.loc[df["Year"] == 2024, "Fraud"].iloc[0])
    ans = round(fraud_2024 / fraud_2001, 4)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
