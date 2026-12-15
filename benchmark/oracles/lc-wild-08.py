"""Oracle for lc-wild-08 (from wildfire-hard-11): US state with highest wildfire acres burned per capita."""
import json
from pathlib import Path
import pandas as pd


def main() -> None:
    df = pd.read_csv(Path("data/Wildfire_Acres_by_State.csv"))
    df = df.dropna(subset=["Total Acres Burned", "Population"]).copy()
    df["acres_per_capita"] = df["Total Acres Burned"] / df["Population"]
    top_state = str(df.loc[df["acres_per_capita"].idxmax(), "State"])
    print(json.dumps(top_state, ensure_ascii=False))


if __name__ == "__main__":
    main()
