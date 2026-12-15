"""Oracle for lc-wild-01 (from wildfire-easy-1): max rolling 3-consecutive-month acres burned since Jan 2000 (NOAA)."""
import json
from pathlib import Path
import pandas as pd


def main() -> None:
    df = pd.read_csv(Path("data/noaa_wildfires_monthly_stats.csv"), skiprows=3)
    df = df[df["Date"] >= 200001].sort_values("Date").reset_index(drop=True)
    df["AbsMonth"] = (df["Date"] // 100) * 12 + (df["Date"] % 100)

    max_acres = 0
    for i in range(len(df) - 2):
        m0, m1, m2 = df["AbsMonth"].iloc[i], df["AbsMonth"].iloc[i + 1], df["AbsMonth"].iloc[i + 2]
        if m1 - m0 == 1 and m2 - m1 == 1:
            total = int(df["Acres Burned"].iloc[i : i + 3].sum())
            if total > max_acres:
                max_acres = total

    print(json.dumps(max_acres, ensure_ascii=False))


if __name__ == "__main__":
    main()
