"""Oracle for lc-bio-01 (counterfactual from biomedical-easy-2): median age of in-study serous tumor patients."""
import json
import warnings
from pathlib import Path
import pandas as pd

warnings.filterwarnings("ignore")


def main() -> None:
    clinical_df = pd.read_excel(Path("data/1-s2.0-S0092867420301070-mmc1.xlsx"))
    in_study = clinical_df[clinical_df["Case_excluded"] == "No"]
    serous_df = in_study[in_study["Histologic_type"] == "Serous"]
    median_age = round(float(serous_df["Age"].dropna().median()), 2)
    print(json.dumps(median_age, ensure_ascii=False))


if __name__ == "__main__":
    main()
