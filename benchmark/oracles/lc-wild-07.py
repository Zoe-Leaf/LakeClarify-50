"""Oracle for lc-wild-07 (from wildfire-easy-9): mean fatalities on low-humidity (<30%) incidents minus overall mean."""
import json
from pathlib import Path
import pandas as pd


def main() -> None:
    df = pd.read_csv(Path("data/Fire_Weather_Data_2002-2014_2016.csv"))
    low_rh_mean = float(df.loc[df["avrh_mean"] < 30, "fatalities_last"].mean())
    overall_mean = float(df["fatalities_last"].mean())
    diff = round(low_rh_mean - overall_mean, 4)
    print(json.dumps(diff, ensure_ascii=False))


if __name__ == "__main__":
    main()
