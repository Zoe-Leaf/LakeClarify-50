"""Oracle script for lc-legal-11 (source: legal-hard-15)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    state_dir = Path("data/csn-data-book-2024-csv/CSVs/State MSA Identity Theft data")
    dfs = []
    for csv_path in sorted(state_dir.glob("*.csv")):
        df = pd.read_csv(csv_path, skiprows=2).dropna()
        df.columns = [c.strip() for c in df.columns]
        df["# of Reports"] = (
            df["# of Reports"]
            .astype(str)
            .str.replace(",", "", regex=False)
            .astype(float)
            .astype(int)
        )
        dfs.append(df[["Metropolitan Area", "# of Reports"]])

    overall = pd.concat(dfs, ignore_index=True).drop_duplicates(
        subset=["Metropolitan Area", "# of Reports"]
    )
    overall["state_part"] = overall["Metropolitan Area"].apply(
        lambda x: str(x).split(",")[1].split()[0] if "," in str(x) else ""
    )
    overall["is_cross_state"] = overall["state_part"].str.contains("-", na=False)
    ans = int(overall.loc[overall["is_cross_state"], "# of Reports"].sum())
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
