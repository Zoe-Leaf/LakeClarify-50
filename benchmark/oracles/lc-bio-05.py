"""Oracle for lc-bio-05 (counterfactual from biomedical-easy-6): most common FIGO_stage among in-study patients Age >= 65."""
import json
import warnings
from pathlib import Path
import pandas as pd

warnings.filterwarnings("ignore")


def main() -> None:
    clinical_df = pd.read_excel(Path("data/1-s2.0-S0092867420301070-mmc1.xlsx"))
    in_study = clinical_df[
        (clinical_df["Case_excluded"] == "No")
        & (clinical_df["Histologic_type"].isin(["Endometrioid", "Serous"]))
    ]
    older = in_study[in_study["Age"] >= 65]
    top_stage = str(older["FIGO_stage"].value_counts().idxmax())
    print(json.dumps(top_stage, ensure_ascii=False))


if __name__ == "__main__":
    main()
