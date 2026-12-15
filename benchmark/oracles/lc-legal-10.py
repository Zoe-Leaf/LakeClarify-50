"""Oracle script for lc-legal-10 (source: legal-hard-14)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd


def main() -> None:
    ne_states = pd.read_csv(Path("data/new_england_states.csv"))["Name"].tolist()
    state_dir = Path("data/csn-data-book-2024-csv/CSVs/State MSA Identity Theft data")

    dfs = []
    for state in ne_states:
        csv_path = state_dir / f"{state.replace(' ', '')}.csv"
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

    overall = pd.concat(dfs, ignore_index=True)
    overall = overall.sort_values("# of Reports", ascending=False)
    overall = overall.drop_duplicates(subset=["Metropolitan Area"], keep="first")
    ans = overall.head(5)["Metropolitan Area"].tolist()
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
