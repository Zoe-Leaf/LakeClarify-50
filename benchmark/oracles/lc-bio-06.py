"""Oracle for lc-bio-06 (from biomedical-easy-9): mean(FDR.phos for CBX3) - mean(FDR.phos for non-CBX3) rounded to 6 decimals."""
import json
import warnings
from pathlib import Path
import pandas as pd

warnings.filterwarnings("ignore")


def main() -> None:
    fdr_df = pd.read_excel(
        Path("data/1-s2.0-S0092867420301070-mmc3.xlsx"),
        sheet_name="F-SS-phospho",
    )
    cbx3_mean = float(fdr_df.loc[fdr_df["Gene"] == "CBX3", "FDR.phos"].mean())
    other_mean = float(fdr_df.loc[fdr_df["Gene"] != "CBX3", "FDR.phos"].mean())
    diff = round(cbx3_mean - other_mean, 6)
    print(json.dumps(diff, ensure_ascii=False))


if __name__ == "__main__":
    main()
