"""Training only. Builds one clean district-crop-year yield table from the three official-statistics sources.

    python -m app.ml.prepare_yield      # writes data/raw/derived/yield_clean.csv and prints the cleaning report

Output columns: district, crop, crop_year, harvest_year, yield_t_ha, source, publication, year_rule.
Raw and derived BBS/FEWS NET rows stay under data/raw (gitignored); see docs/data-sources.md.

Year rules (evidence in docs/data-sources.md and tests/test_yield_data.py):
  FEWS NET labels each value with a "period year" Y that is not the harvest year for every crop.
  boro           Y -> crop year (Y-2)-(Y-1), harvested Apr-May of Y-1           verified: datasets 2 and 4, all publications
  aman, aus      Y -> crop year (Y-1)-Y,     harvested in calendar year Y-1      verified: dataset 2 (Yearbooks 2016-2022)
  wheat          Y -> crop year (Y-1)-Y,     harvested Feb-Mar of Y              verified: AgriClimateBD 2020-21 (52/55)
  mustard, mung  assumed as wheat; NOT verified (no BBS table reachable), so never joined to weather.
  Aus and Aman harvest years follow dataset 2's season windows (Aus Mar-Aug, Aman Jul-Dec of the crop year's first year).
"""
import json
from pathlib import Path

import pandas as pd

from app.config import ROOT
from app.ml.districts import canon

RAW = ROOT / "data" / "raw"
FEWS = RAW / "fews" / "cropproductionfacts.csv"
DS2 = RAW / "growing_season/inner/Growing_Season_Climate_Rice_Bangladesh_Replication/Rice_Yield_2015_2024_Audited.csv"
DS4 = RAW / "boro_framework/bd-boro-data-framework-main/v2/data/bronze/bbs/bbs_boro_district_year.csv"
OUT = RAW / "derived" / "yield_clean.csv"
CROPS = ("aman", "aus", "boro", "wheat", "mustard", "mung")
FEWS_CROPS = {("Rice (Paddy)", "Aman (PS)"): "aman", ("Rice (Paddy)", "Aus (PS)"): "aus",
              ("Rice (Paddy)", "Boro (PS)"): "boro", ("Wheat Grain", "All (PS)"): "wheat",
              ("Rape/Mustard", "All (PS)"): "mustard", ("Gram (Green)", "All (PS)"): "mung"}
DISTRICT_SETS = ("BD1995", "BD2010", "BD2015")  # 64-district boundary sets; BD1983/BD1984 are old greater districts
# Some crop-years coded with the 64-district sets still report only the 23 greater districts (same names, larger
# areas): Aman/Aus 2004-06, Boro 2005-07, mustard/mung 2008-13. A crop-year whose units all fall in this set is dropped.
GREATER_DISTRICTS = frozenset({
    "Bandarban", "Barisal", "Bogra", "Chittagong", "Comilla", "Dhaka", "Dinajpur", "Faridpur", "Jamalpur", "Jessore",
    "Khagrachhari", "Khulna", "Kishoreganj", "Kushtia", "Mymensingh", "Noakhali", "Pabna", "Patuakhali", "Rajshahi",
    "Rangamati", "Rangpur", "Sylhet", "Tangail"})
# Plausibility ceilings in t/ha, fixed before modelling. Only impossible highs are cut; low yields (floods) stay.
CEILING = {"aman": 6.0, "aus": 6.0, "boro": 8.0, "wheat": 6.0, "mustard": 2.5, "mung": 2.5}
CORRUPT_FEWS_YEARS = {("mustard", 2021), ("mung", 2021)}  # whole year 5-7x normal (FEWS period year)
EXCLUDE = {("Chandpur", "boro", "2016-17"): "yearbook area 110,467 ha vs ~62,000 normal; production also inflated"}
YEAR_RULE = {"boro": "verified", "aman": "verified", "aus": "verified", "wheat": "verified",
             "mustard": "unverified", "mung": "unverified"}
PRIORITY = {"aman": ("dataset2", "fews"), "aus": ("dataset2", "fews"), "boro": ("dataset4", "dataset2", "fews"),
            "wheat": ("fews",), "mustard": ("fews",), "mung": ("fews",)}


def crop_year(first: int) -> str:
    return f"{first}-{(first + 1) % 100:02d}"


def fews_years(crop: str, period_year: int) -> tuple[str, int]:
    """FEWS NET period year -> (crop year, harvest year) for one crop."""
    if crop == "boro":
        return crop_year(period_year - 2), period_year - 1
    if crop in ("aman", "aus"):
        return crop_year(period_year - 1), period_year - 1
    if crop in ("wheat", "mustard", "mung"):
        return crop_year(period_year - 1), period_year
    raise ValueError(crop)


def harvest_from_crop_year(crop: str, cy: str) -> int:
    """Harvest year from a BBS crop year 'YYYY-YY' (Aus/Aman in the first year, Boro/rabi crops in the second)."""
    first = int(cy[:4])
    return first if crop in ("aman", "aus") else first + 1


def load_fews(path: Path = FEWS) -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df["crop"] = [FEWS_CROPS.get(k) for k in zip(df["product"], df["crop_production_system"])]
    df = df[(df["crop"].notna()) & (df["indicator"] == "Yield")]
    counts = {"fews_yield_rows_six_crops": len(df)}
    old = ~df["fnid"].str[:6].isin(DISTRICT_SETS)
    counts["drop_old_greater_districts"] = int(old.sum())
    df = df[~old]
    empty = (df["status"] != "Collected") | (df["value"].str.strip() == "")
    counts["drop_not_collected_or_empty"] = int(empty.sum())
    df = df[~empty].copy()
    df["period_year"] = df["period_date"].str[:4].astype(int)
    units = df.groupby(["crop", "period_year"])["admin_2"].agg(lambda s: frozenset(s) <= GREATER_DISTRICTS)
    greater = [units[(c, y)] for c, y in zip(df["crop"], df["period_year"])]
    counts["drop_greater_districts_under_new_codes"] = int(sum(greater))
    counts["greater_district_years_dropped"] = sorted(f"{c}:{y}" for (c, y), g in units.items() if g)
    df = df.loc[[not g for g in greater]]
    bad =[(c, y) in CORRUPT_FEWS_YEARS for c, y in zip(df["crop"], df["period_year"])]
    counts["drop_mustard_mung_2021"] = int(sum(bad))
    df = df.loc[[not b for b in bad]]
    yrs = [fews_years(c, y) for c, y in zip(df["crop"], df["period_year"])]
    out = pd.DataFrame({"district": df["admin_2"].map(canon), "crop": df["crop"], "crop_year": [a for a, _ in yrs],
                        "harvest_year": [b for _, b in yrs], "yield_t_ha": df["value"].astype(float),
                        "source": "fews", "publication": df["publication_name"]})
    return out, counts


def load_ds2(path: Path = DS2) -> pd.DataFrame:
    df = pd.read_csv(path)
    crop = df["crop"].str.lower()
    return pd.DataFrame({"district": df["district"].map(canon), "crop": crop, "crop_year": df["crop_year"],
                         "harvest_year": [harvest_from_crop_year(c, cy) for c, cy in zip(crop, df["crop_year"])],
                         "yield_t_ha": df["yield_t_ha"].astype(float), "source": "dataset2",
                         "publication": "BRRI district table (compiled from BBS), audited, Islam 2026"})


def load_ds4(path: Path = DS4) -> pd.DataFrame:
    df = pd.read_csv(path)
    return pd.DataFrame({"district": df["district"].map(canon), "crop": "boro", "crop_year": df["crop_year"],
                         "harvest_year": df["harvest_year"].astype(int), "yield_t_ha": df["yield_t_ha"].astype(float),
                         "source": "dataset4", "publication": "BBS Yearbook " + df["book_year"].astype(str)})


def clean(rows: pd.DataFrame, counts: dict) -> pd.DataFrame:
    """Apply the fixed rules, then keep one row per district-crop-crop_year by source priority."""
    n0 = len(rows)
    rows = rows[rows["yield_t_ha"] > 0]
    counts["drop_zero_yield"] = n0 - len(rows)
    high = rows["yield_t_ha"] > rows["crop"].map(CEILING)
    counts["drop_above_ceiling"] = int(high.sum())
    counts["drop_above_ceiling_by_crop"] = rows[high].groupby("crop").size().to_dict()
    rows = rows[~high]
    ex = [(d, c, y) in EXCLUDE for d, c, y in zip(rows["district"], rows["crop"], rows["crop_year"])]
    counts["drop_known_source_error"] = int(sum(ex))
    rows = rows.loc[[not e for e in ex]].copy()
    rank = {(c, s): i for c, srcs in PRIORITY.items() for i, s in enumerate(srcs)}
    rows["_rank"] = [rank.get((c, s), 99) for c, s in zip(rows["crop"], rows["source"])]
    rows = rows[rows["_rank"] < 99]
    before = len(rows)
    rows = rows.sort_values("_rank").drop_duplicates(["district", "crop", "crop_year"], keep="first")
    counts["merged_duplicate_source_rows"] = before - len(rows)
    rows = rows.drop(columns="_rank")
    rows["year_rule"] = rows["crop"].map(YEAR_RULE)
    return rows.sort_values(["crop", "district", "harvest_year"]).reset_index(drop=True)


def agreement(rows: pd.DataFrame) -> dict:
    """Where two sources give the same district-crop-year, how often do they agree within 0.02 t/ha?"""
    out = {}
    for crop, g in rows.groupby("crop"):
        p = g.pivot_table(index=["district", "crop_year"], columns="source", values="yield_t_ha", aggfunc="first")
        srcs = list(p.columns)
        for i, a in enumerate(srcs):
            for b in srcs[i + 1:]:
                both = p[[a, b]].dropna()
                if len(both):
                    out[f"{crop}:{a}~{b}"] = f"{int(((both[a] - both[b]).abs() < 0.02).sum())}/{len(both)}"
    return out


def build() -> tuple[pd.DataFrame, dict]:
    fews, counts = load_fews()
    allrows = pd.concat([fews, load_ds2(), load_ds4()], ignore_index=True)
    counts["rows_in"] = {s: int(n) for s, n in allrows.groupby("source").size().items()}
    counts["source_agreement_before_merge"] = agreement(allrows[allrows["yield_t_ha"] > 0])
    clean_rows = clean(allrows, counts)
    unknown = sorted(set(clean_rows["district"]) - set(load_ds2()["district"]))
    if unknown:
        raise ValueError(f"District names with no canonical match: {unknown}")
    counts["rows_out"] = len(clean_rows)
    counts["rows_out_by_crop"] = clean_rows.groupby("crop").size().to_dict()
    counts["harvest_years_by_crop"] = {c: [int(g.min()), int(g.max())] for c, g in clean_rows.groupby("crop")["harvest_year"]}
    counts["rows_out_by_source"] = {f"{c}:{s}": int(n) for (c, s), n in clean_rows.groupby(["crop", "source"]).size().items()}
    return clean_rows, counts


if __name__ == "__main__":
    rows, report = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows.to_csv(OUT, index=False)
    print(json.dumps(report, indent=2, default=str))
    print("wrote", OUT)
