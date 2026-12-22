"""Shared loaders for Week 2. Read-only with respect to Week 1 artifacts.

Tract flood groups are re-derived with exactly the Week 1 rule (src/2_descriptives/descriptives.py,
build_tract_groups) and verified against output/tables/flood_group_bin_edges.csv,
so we never call the Week 1 function (it rewrites that CSV as a side effect).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
TABLES = ROOT / "output" / "tables"
FIGS = ROOT / "output" / "figures"
SEED = 20241113

QLAB = [f"Q{i}" for i in range(1, 6)]
MEASURE_COL = {"inland": "IFLD_ALRB", "coastal": "CFLD_ALRB0", "combined": "FLD_ALRB_COMBINED"}
# Reference category for quintile dummies. Coastal has a "None" group (no coastal risk)
# below Q1; it is the reference and the Q5-vs-Q1 contrast is also reported.
REFERENCE = {"inland": "Q1", "coastal": "None", "combined": "Q1"}


def load_tracts() -> pd.DataFrame:
    t = pd.read_parquet(PROC / "tracts.parquet")
    t = t[t["nri_acs"] != "right_only"].copy()
    assert len(t) == 9106 and t["tract_fips"].is_unique
    t["county_fips"] = t["tract_fips"].str[:5]
    t["CFLD_ALRB0"] = t["CFLD_ALRB"].fillna(0.0)
    t["FLD_ALRB_COMBINED"] = t["IFLD_ALRB"] + t["CFLD_ALRB0"]
    t["grp_inland"] = pd.qcut(t["IFLD_ALRB"], 5, labels=QLAB).astype(str)
    t["grp_combined"] = pd.qcut(t["FLD_ALRB_COMBINED"], 5, labels=QLAB).astype(str)
    pos = t["CFLD_ALRB0"] > 0
    t["grp_coastal"] = "None"
    t.loc[pos, "grp_coastal"] = pd.qcut(t.loc[pos, "CFLD_ALRB0"], 5, labels=QLAB).astype(str)
    _verify_against_week1(t)
    return t


def _verify_against_week1(t: pd.DataFrame) -> None:
    e = pd.read_csv(TABLES / "flood_group_bin_edges.csv", keep_default_na=False)
    for m, col in MEASURE_COL.items():
        got = t.groupby("grp_" + m)[col].agg(["min", "max", "size"])
        ref = e[e["measure"] == m].set_index("group")
        for g in got.index:
            assert got.loc[g, "size"] == ref.loc[g, "n_tracts"], (m, g)
            assert np.isclose(got.loc[g, "min"], ref.loc[g, "min"], rtol=1e-9, atol=0), (m, g)
            assert np.isclose(got.loc[g, "max"], ref.loc[g, "max"], rtol=1e-9, atol=0), (m, g)


def load_applications() -> pd.DataFrame:
    """Matched applications (243,952) with tract groups and county from tract FIPS."""
    df = pd.read_parquet(PROC / "hmda_nri_joined.parquet")
    df = df[df["nri_match"]].copy()
    t = load_tracts()
    keep = ["tract_fips", "county_fips", "CFLD_ALRB0", "FLD_ALRB_COMBINED",
            "grp_inland", "grp_coastal", "grp_combined"]
    df = df.drop(columns=["tract_fips"]).merge(t[keep], left_on="census_tract",
                                               right_on="tract_fips", how="left", validate="m:1")
    assert df["county_fips"].notna().all()
    return df
