"""Oracle script for lc-legal-12 (source: legal-hard-16)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd


def pretty_state_name(stem: str) -> str:
    if stem == "DistrictofColumbia":
        return "District of Columbia"
    return re.sub(r"(?<!^)([A-Z])", r" \1", stem)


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
        df["state_name"] = pretty_state_name(csv_path.stem)
        dfs.append(df[["state_name", "Metropolitan Area", "# of Reports"]])

    overall = pd.concat(dfs, ignore_index=True)
    overall = overall.groupby("state_name").filter(lambda g: len(g) >= 2).copy()
    overall["concentration"] = overall["# of Reports"] / overall.groupby("state_name")[
        "# of Reports"
    ].transform("sum")
    ans = str(overall.sort_values("concentration", ascending=False).iloc[0]["state_name"])
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
