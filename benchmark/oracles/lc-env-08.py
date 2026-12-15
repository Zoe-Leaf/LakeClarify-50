"""Oracle for lc-env-08 (source: environment-hard-9, pandas 3 & per-beach clean)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

BEACH_TO_FILE_AND_FILTER: list[tuple[str, str, str | None]] = [
    ("Constitution Beach", "constitution_beach_datasheet.csv", None),
    ("Pleasure Bay Beach", "pleasure_bay_and_castle_island_beach_datasheet.csv", "pleasure bay"),
    ("Castle Island Beach", "pleasure_bay_and_castle_island_beach_datasheet.csv", "castle island"),
    ("City Point Beach", "city_point_beach_datasheet.csv", None),
    ("M Street Beach", "m_street_beach_datasheet.csv", None),
    ("Carson Beach", "carson_beach_datasheet.csv", None),
    ("Malibu Beach", "malibu_beach_datasheet.csv", None),
    ("Tenean Beach", "tenean_beach_datasheet.csv", None),
    ("Wollaston Beach", "wollaston_beach_datasheet.csv", None),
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
    tidy["Year"] = tidy["Date"].astype(str).str.split(", ").str[-1].astype(int)
    tidy["Enterococcus_num"] = [
        _parse_enterococcus(t, e) for t, e in zip(tidy["Tag"], tidy["Enterococcus"])
    ]
    return tidy


def main() -> None:
    official_names = [
        line.strip()
        for line in Path("data/boston-harbor-beaches.txt").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    official_set = set(official_names)

    cache: dict[str, pd.DataFrame] = {}
    compliant_beaches: list[str] = []

    for beach_name, fname, loc_substr in BEACH_TO_FILE_AND_FILTER:
        if beach_name not in official_set:
            continue
        if fname not in cache:
            cache[fname] = load_beach_datasheet(Path("data") / fname)
        df = cache[fname]
        sub = df[(df["Year"] >= 2020) & (df["Year"] <= 2024)]
        if loc_substr is not None:
            sub = sub[sub["Location"].astype(str).str.lower().str.contains(loc_substr, na=False)]
        valid = sub[sub["Enterococcus_num"].notna()]
        if len(valid) > 0 and int((valid["Enterococcus_num"] > 104.0).sum()) == 0:
            compliant_beaches.append(beach_name)

    # Order cleanly as Pleasure Bay, Castle Island, City Point (order-independent in verifier)
    print(json.dumps(compliant_beaches, ensure_ascii=False))


if __name__ == "__main__":
    main()
