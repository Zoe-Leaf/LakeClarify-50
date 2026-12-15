"""Oracle for lc-env-09 (source: environment-hard-10, upstream bug fix: pandas 3 + true Tag '<'->x/2, '>'->x parsing)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

BOSTON_HARBOR_DATASHEETS = [
    "constitution_beach_datasheet.csv",
    "pleasure_bay_and_castle_island_beach_datasheet.csv",
    "city_point_beach_datasheet.csv",
    "m_street_beach_datasheet.csv",
    "carson_beach_datasheet.csv",
    "malibu_beach_datasheet.csv",
    "tenean_beach_datasheet.csv",
    "wollaston_beach_datasheet.csv",
]


def _parse_enterococcus(tag_val: object, ent_val: object) -> float:
    if pd.isna(ent_val):
        return np.nan
    s = str(ent_val).strip().replace(",", "")
    if not s:
        return np.nan
    tag = "" if pd.isna(tag_val) else str(tag_val).strip()
    if s.startswith("<"):
        m = re.search(r"[\d.]+", s)
        return float(m.group(0)) / 2.0 if m else np.nan
    if s.startswith(">"):
        m = re.search(r"[\d.]+", s)
        return float(m.group(0)) if m else np.nan
    try:
        num = float(s)
    except ValueError:
        return np.nan
    if tag == "<":
        return num / 2.0
    if tag == ">":
        return num
    return num


def load_beach_datasheet(fp: Path) -> pd.DataFrame:
    df = pd.read_csv(fp, skiprows=1, header=[0, 1])
    cols = df.columns.to_frame()
    cols[0] = cols[0].replace(r"^Unnamed.*", np.nan, regex=True).ffill()
    df.columns = [
        f"{str(c0).strip()}_{str(c1).strip()}" if pd.notna(c0) else str(c1).strip()
        for c0, c1 in cols.itertuples(index=False, name=None)
    ]
    loc_cols = [c for c in df.columns if "Tag" in c or "Enterococcus" in c]
    id_cols = [c for c in df.columns if c not in loc_cols]
    melted = df.melt(id_vars=id_cols, value_vars=loc_cols, var_name="Variable", value_name="Value")
    melted["Location"] = melted["Variable"].str.split("_", n=1).str[0]
    melted["Measure"] = melted["Variable"].str.split("_", n=1).str[1]
    tidy = melted.pivot(index=id_cols + ["Location"], columns="Measure", values="Value").reset_index()
    tidy.columns.name = None
    tidy["3-Day Rain"] = pd.to_numeric(tidy["3-Day Rain"], errors="coerce").astype(float)
    tidy["Enterococcus_num"] = [
        _parse_enterococcus(t, e) for t, e in zip(tidy["Tag"], tidy["Enterococcus"])
    ]
    return tidy


def main() -> None:
    ej = pd.read_csv(Path("data/environmental-justice-populations.csv"))
    ej_gt_90 = set(
        ej.loc[pd.to_numeric(ej["Percent of population in EJ BGs"], errors="coerce") > 90.0, "Municipality"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    testing_2023 = pd.read_csv(Path("data/water-body-testing-2023.csv"))
    marine = testing_2023[
        testing_2023["Beach Type Description"].astype(str).str.strip().str.lower() == "marine"
    ].copy()
    marine_ej90 = marine[marine["Community"].astype(str).str.strip().str.lower().isin(ej_gt_90)]
    ej90_base_beaches = set(
        marine_ej90["Beach Name"].astype(str).str.split("@").str[0].str.strip().str.lower()
    )

    harbor_beaches = [
        line.strip().lower().removesuffix(" beach").strip()
        for line in Path("data/boston-harbor-beaches.txt").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    matched_beaches = sorted(set(harbor_beaches).intersection(ej90_base_beaches))

    target_files: list[str] = []
    for beach in matched_beaches:
        slug = beach.replace(" ", "_")
        for fname in BOSTON_HARBOR_DATASHEETS:
            if slug in fname and fname not in target_files:
                target_files.append(fname)

    frames = [load_beach_datasheet(Path("data") / fname) for fname in target_files]
    combined = pd.concat(frames, ignore_index=True)
    corr = float(combined["3-Day Rain"].corr(combined["Enterococcus_num"], method="pearson"))
    print(json.dumps(round(corr, 3), ensure_ascii=False))


if __name__ == "__main__":
    main()
