"""Oracle for lc-bio-02 (from biomedical-hard-3): age of in-study patient with lowest (most negative) APP_Z_score."""
import json
import warnings
from pathlib import Path
import pandas as pd

warnings.filterwarnings("ignore")


def main() -> None:
    clinical_df = pd.read_excel(Path("data/1-s2.0-S0092867420301070-mmc1.xlsx"))
    case_df = clinical_df[
        (clinical_df["Case_excluded"] == "No")
        & (clinical_df["Histologic_type"].isin(["Endometrioid", "Serous"]))
    ]
    tmb_df = pd.read_excel(
        Path("data/1-s2.0-S0092867420301070-mmc7.xlsx"),
        sheet_name="B-APM subtypes",
    )
    merged = tmb_df.merge(case_df[["idx", "Age"]], on="idx", how="inner")
    min_row = merged.loc[merged["APP_Z_score"].idxmin()]
    age = int(round(float(min_row["Age"])))
    print(json.dumps(age, ensure_ascii=False))


if __name__ == "__main__":
    main()
