"""Oracle script for lc-legal-01 (source: legal-hard-1)."""
from __future__ import annotations

import json
import re
from io import StringIO
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup


def normalize_msa(name: str) -> str:
    s = str(name).strip().lower()
    s = re.sub(r"\s*(metropolitan statistical area|msa)$", "", s)
    s = re.sub(r"[^a-z0-9]+", "", s)
    return s


def read_state_msa_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, skiprows=2).dropna()
    df.columns = [c.strip() for c in df.columns]
    df["# of Reports"] = (
        df["# of Reports"]
        .astype(str)
        .str.replace(",", "", regex=False)
        .astype(float)
        .astype(int)
    )
    return df[["Metropolitan Area", "# of Reports"]]


def main() -> None:
    html_path = Path("data/metropolitan_statistics.html")
    soup = BeautifulSoup(html_path.read_text(encoding="utf-8"), "lxml")
    target_caption = "the 387 metropolitan statistical areas of the united states"
    df_pop = None
    for table in soup.find_all("table"):
        cap = table.find("caption")
        if cap and target_caption in cap.text.lower():
            df_pop = pd.read_html(StringIO(str(table)))[0]
            break
    if df_pop is None:
        raise ValueError("Target metropolitan population table not found in HTML.")

    df_pop["pop_2023"] = (
        df_pop["2020 census"] + 0.75 * (df_pop["2024 estimate"] - df_pop["2020 census"])
    ).astype(int)
    df_pop["msa_key"] = df_pop["Metropolitan statistical area"].apply(normalize_msa)
    df_pop = df_pop.drop_duplicates(subset=["msa_key"])

    state_dir = Path("data/csn-data-book-2024-csv/CSVs/State MSA Identity Theft data")
    df_reports = pd.concat(
        [read_state_msa_csv(p) for p in sorted(state_dir.glob("*.csv"))],
        ignore_index=True,
    )
    df_reports["msa_key"] = df_reports["Metropolitan Area"].apply(normalize_msa)
    df_reports = df_reports.drop_duplicates(subset=["Metropolitan Area", "# of Reports"])

    merged = pd.merge(df_reports, df_pop, on="msa_key", how="inner")
    large = merged[merged["pop_2023"] > 1_000_000]
    ans = round(float(large["# of Reports"].mean()), 4)
    print(json.dumps(ans, ensure_ascii=False))


if __name__ == "__main__":
    main()
