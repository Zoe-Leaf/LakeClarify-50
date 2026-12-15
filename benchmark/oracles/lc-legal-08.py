"""Oracle script for lc-legal-08 (source: legal-easy-10, counterfactual: Fraud >= 45%)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    path = Path("data/csn-data-book-2024-csv/CSVs/2024_CSN_Number_of_Reports_by_Type.csv")
    df = pd.read_csv(path, skiprows=2).dropna()
    df.columns = [c.strip() for c in df.columns]
    df["Year"] = df["Year"].astype(int)
    for col in ("Fraud", "Identity Theft", "Other"):
        df[col] = df[col].astype(str).str.replace(",", "", regex=False).astype(int)

    df["total"] = df["Fraud"] + df["Identity Theft"] + df["Other"]
    df["fraud_share"] = df["Fraud"] / df["total"]
    ans = sorted(int(y) for y in df.loc[df["fraud_share"] >= 0.45, "Year"].tolist())
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
