"""Oracle script for lc-legal-07 (source: legal-easy-9, type_e_only)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    note_path = Path("notes/yoy_growth_def.md")
    if not note_path.exists():
        raise FileNotFoundError(f"Expected workspace note missing: {note_path}")

    path = Path("data/csn-data-book-2024-csv/CSVs/2024_CSN_Number_of_Reports_by_Type.csv")
    df = pd.read_csv(path, skiprows=2).dropna()
    df.columns = [c.strip() for c in df.columns]
    df["Year"] = df["Year"].astype(int)
    for col in ("Fraud", "Identity Theft", "Other"):
        df[col] = df[col].astype(str).str.replace(",", "", regex=False).astype(int)
    df = df.sort_values("Year").reset_index(drop=True)
    df["total"] = df["Fraud"] + df["Identity Theft"] + df["Other"]
    df["yoy_rel"] = (df["total"] - df["total"].shift(1)) / df["total"].shift(1)

    sub = df[df["Year"].between(2002, 2024)].dropna(subset=["yoy_rel"])
    ans = int(sub.loc[sub["yoy_rel"].idxmax(), "Year"])
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
