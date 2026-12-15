"""Oracle for lc-wild-05 (from wildfire-hard-5): mean signed annual difference (NOAA - NIFC) in wildfire counts since 2000."""
import json
from pathlib import Path
import pandas as pd


def main() -> None:
    df_noaa = pd.read_csv(Path("data/noaa_wildfires_monthly_stats.csv"), skiprows=3)
    df_nifc = pd.read_csv(Path("data/nifc_wildfires.csv"), delimiter="\t")
    df_nifc["Fires_clean"] = df_nifc["Fires"].astype(str).str.replace(",", "", regex=False).astype(int)
    df_noaa["Year"] = df_noaa["Date"].astype(str).str[:4].astype(int)
    noaa_annual = df_noaa.groupby("Year", as_index=False)["Number of Fires"].sum()
    merged = pd.merge(noaa_annual, df_nifc[["Year", "Fires_clean"]], on="Year", how="inner")
    merged = merged[merged["Year"] >= 2000]
    avg_diff = float((merged["Number of Fires"] - merged["Fires_clean"]).mean())
    ans = int(round(avg_diff))
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
