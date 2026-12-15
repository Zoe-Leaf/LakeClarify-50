"""Oracle for lc-wild-06 (counterfactual from wildfire-hard-6): Spearman correlation between NOAA-NIFC fire count gap and acres gap."""
import json
from pathlib import Path
import pandas as pd
from scipy.stats import spearmanr


def main() -> None:
    df_noaa = pd.read_csv(Path("data/noaa_wildfires_monthly_stats.csv"), skiprows=3)
    df_nifc = pd.read_csv(Path("data/nifc_wildfires.csv"), delimiter="\t")
    df_nifc["Fires_clean"] = df_nifc["Fires"].astype(str).str.replace(",", "", regex=False).astype(int)
    df_nifc["Acres_clean"] = (
        df_nifc["Acres"].astype(str).str.replace("*", "", regex=False).str.replace(",", "", regex=False).astype(int)
    )
    df_noaa["Year"] = df_noaa["Date"].astype(str).str[:4].astype(int)
    noaa_annual = df_noaa.groupby("Year", as_index=False).agg(
        {"Number of Fires": "sum", "Acres Burned": "sum"}
    )
    merged = pd.merge(
        noaa_annual,
        df_nifc[["Year", "Fires_clean", "Acres_clean"]],
        on="Year",
        how="inner",
    )
    fire_diff = merged["Number of Fires"] - merged["Fires_clean"]
    acres_diff = merged["Acres Burned"] - merged["Acres_clean"]
    rho, _ = spearmanr(fire_diff, acres_diff)
    ans = round(float(rho), 3)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
