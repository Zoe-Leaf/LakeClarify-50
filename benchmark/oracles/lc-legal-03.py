"""Oracle script for lc-legal-03 (source: legal-easy-4, type_e_only)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    note_path = Path("notes/ftc_web_fraud_guide.md")
    if not note_path.exists():
        raise FileNotFoundError(f"Expected workspace note missing: {note_path}")

    path = Path("data/csn-data-book-2024-csv/CSVs/2024_CSN_Data_Contributors.csv")
    df = pd.read_csv(path, skiprows=3).dropna()
    df.columns = [c.strip() for c in df.columns]
    df = df[df["Year"].astype(str).str.strip().str.isdigit()].copy()
    df["Year"] = df["Year"].astype(int)
    df["# of Reports"] = (
        df["# of Reports"].astype(str).str.replace(",", "", regex=False).astype(int)
    )

    mask = df["Year"].between(2022, 2024) & (
        df["Data Contributor"].astype(str).str.strip() == "FTC - Web Reports (Fraud & Other)"
    )
    ans = int(df.loc[mask, "# of Reports"].sum())
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
