"""Oracle for lc-env-07 (source: environment-hard-8, pandas 3 & censored-value clean)."""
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
    tidy["1-Day Rain"] = pd.to_numeric(tidy["1-Day Rain"], errors="coerce").astype(float)
    tidy["Enterococcus_num"] = [
        _parse_enterococcus(t, e) for t, e in zip(tidy["Tag"], tidy["Enterococcus"])
    ]
    return tidy


def main() -> None:
    n_exceed = 0
    n_rain_24h = 0
    for fname in BOSTON_HARBOR_DATASHEETS:
        tidy = load_beach_datasheet(Path("data") / fname)
        failing = tidy[tidy["Enterococcus_num"] > 104.0]
        n_exceed += len(failing)
        n_rain_24h += int((failing["1-Day Rain"] > 0.0).sum())

    pct = (float(n_rain_24h) / float(n_exceed)) * 100.0
    print(json.dumps(round(pct, 2), ensure_ascii=False))


if __name__ == "__main__":
    main()
