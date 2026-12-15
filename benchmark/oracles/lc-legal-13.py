"""Oracle script for lc-legal-13 (source: legal-hard-29)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    state_dir = Path("data/csn-data-book-2024-csv/CSVs/State MSA Fraud and Other data")
    best_area = ""
    best_pct = -1.0

    for csv_path in sorted(state_dir.glob("*.csv")):
        if "PuertoRico" in csv_path.stem or "Columbia" in csv_path.stem:
            continue
        df = pd.read_csv(csv_path, skiprows=2).dropna()
        df.columns = [c.strip() for c in df.columns]
        if len(df) < 5:
            continue
        df["# of Reports"] = (
            df["# of Reports"]
            .astype(str)
            .str.replace(",", "", regex=False)
            .astype(float)
            .astype(int)
        )
        total_state_reports = float(df["# of Reports"].sum())
        df["state_part"] = df["Metropolitan Area"].apply(
            lambda x: str(x).split(",")[1].split()[0] if "," in str(x) else ""
        )
        df["is_cross_state"] = df["state_part"].str.contains("-", na=False)
        df["fraud_pct"] = df["# of Reports"] / total_state_reports

        single_state = df.loc[~df["is_cross_state"]].sort_values("fraud_pct", ascending=False)
        if not single_state.empty:
            top = single_state.iloc[0]
            if float(top["fraud_pct"]) > best_pct:
                best_pct = float(top["fraud_pct"])
                best_area = str(top["Metropolitan Area"])

    print(json.dumps(best_area, ensure_ascii=False))


if __name__ == "__main__":
    main()
