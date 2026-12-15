"""Oracle for lc-wild-09 (from wildfire-hard-14): Pearson correlation between 2024 state unsafe AQI proportion and wildfire acres burned."""
import json
from pathlib import Path
import pandas as pd


def main() -> None:
    aqi_df = pd.read_csv(Path("data/annual_aqi_by_county_2024.csv"))
    aqi_df["bad_days"] = (
        aqi_df["Unhealthy Days"]
        + aqi_df["Very Unhealthy Days"]
        + aqi_df["Hazardous Days"]
    )
    aqi_df["bad_days_prop"] = aqi_df["bad_days"] / aqi_df["Days with AQI"]
    aqi_state = aqi_df.groupby("State", as_index=False)["bad_days_prop"].mean()

    acres_df = pd.read_csv(Path("data/Wildfire_Acres_by_State.csv"))
    merged = aqi_state.merge(
        acres_df[["State", "Total Acres Burned"]],
        on="State",
        how="left",
    )
    merged["bad_days_prop"] = pd.to_numeric(merged["bad_days_prop"], errors="coerce")
    merged["Total Acres Burned"] = pd.to_numeric(merged["Total Acres Burned"], errors="coerce")
    corr = float(merged[["bad_days_prop", "Total Acres Burned"]].corr().iloc[0, 1])
    ans = round(corr, 2)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
