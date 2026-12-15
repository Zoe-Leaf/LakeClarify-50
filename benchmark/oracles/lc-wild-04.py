"""Oracle for lc-wild-04 (from wildfire-hard-4): max annual NIFC suppression cost per human-caused acre burned."""
import json
from pathlib import Path
import pandas as pd


def main() -> None:
    df_costs = pd.read_csv(Path("data/nifc_suppression_costs.csv"), delimiter="\t")
    df_acres = pd.read_csv(Path("data/nifc_human_caused_acres.csv"), delimiter="\t")
    df_costs["cost_clean"] = (
        df_costs["Total"].astype(str).str.replace("$", "", regex=False).str.replace(",", "", regex=False).astype(float)
    )
    df_acres["acres_clean"] = df_acres["Total"].astype(str).str.replace(",", "", regex=False).astype(float)
    merged = pd.merge(df_acres[["Year", "acres_clean"]], df_costs[["Year", "cost_clean"]], on="Year", how="inner")
    merged["cost_per_acre"] = merged["cost_clean"] / merged["acres_clean"]
    ans = round(float(merged["cost_per_acre"].max()), 2)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
