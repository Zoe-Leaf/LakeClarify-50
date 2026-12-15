"""Oracle for lc-bio-04 (counterfactual from biomedical-hard-5): mean linear variants per Mbp for in-study serous tumors."""
import json
import warnings
from pathlib import Path
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")


def main() -> None:
    clinical_df = pd.read_excel(Path("data/1-s2.0-S0092867420301070-mmc1.xlsx"))
    serous_cases = clinical_df[
        (clinical_df["Case_excluded"] == "No")
        & (clinical_df["Histologic_type"] == "Serous")
    ]["idx"].tolist()
    tmb_df = pd.read_excel(
        Path("data/1-s2.0-S0092867420301070-mmc7.xlsx"),
        sheet_name="B-APM subtypes",
    )
    sub = tmb_df[tmb_df["idx"].isin(serous_cases)]
    linear_vpm = np.power(2.0, sub["Log2_variant_per_Mbp"].dropna().to_numpy(dtype=float))
    ans = round(float(np.mean(linear_vpm)), 4)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
