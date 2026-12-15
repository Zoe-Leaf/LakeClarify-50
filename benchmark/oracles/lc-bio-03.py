"""Oracle for lc-bio-03 (from biomedical-hard-4): unique FIGO histological grades for peptide HPKPEVLGSSADGALLVSLDGLR."""
import json
import warnings
from pathlib import Path
import pandas as pd

warnings.filterwarnings("ignore")


def main() -> None:
    clinical_df = pd.read_excel(Path("data/1-s2.0-S0092867420301070-mmc1.xlsx"))
    peptide_dfs = pd.read_excel(
        Path("data/1-s2.0-S0092867420301070-mmc4.xlsx"),
        sheet_name=None,
    )
    peptide_df = pd.concat(
        [df for name, df in peptide_dfs.items() if name != "README"],
        ignore_index=True,
    )
    matched = peptide_df[peptide_df["Peptide"] == "HPKPEVLGSSADGALLVSLDGLR"]
    sample_ids: list[str] = []
    for raw in matched["Samples_With_Peptide"].dropna():
        sample_ids.extend(s.strip() for s in str(raw).split(",") if s.strip())
    samples_df = clinical_df[clinical_df["idx"].isin(sample_ids)]
    grades = sorted(samples_df["Histologic_Grade_FIGO"].dropna().astype(str).unique().tolist())
    print(json.dumps(grades, ensure_ascii=False))


if __name__ == "__main__":
    main()
