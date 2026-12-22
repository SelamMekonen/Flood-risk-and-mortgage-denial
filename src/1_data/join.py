"""Join cleaned HMDA to NRI v1.20 tracts (and ACS 2023 5-yr) on 11-digit tract FIPS.

Writes data/processed/hmda_nri_joined.parquet, data/processed/tracts.parquet,
output/tables/join_match_rate.csv, output/tables/join_unmatched_tracts.csv.
Stops (raises) if the application-level match rate is below 95%.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
TABLES = ROOT / "output" / "tables"
NRI_CSV = ROOT / "data" / "raw" / "nri" / "nri_census_tracts_CA_v1.20.csv"
ACS_CSV = ROOT / "data" / "raw" / "acs" / "acs5_2023_ca_tract.csv"

NRI_STR = ["NRI_ID", "STATEFIPS", "COUNTYFIPS", "STCOFIPS", "TRACT", "TRACTFIPS"]
NRI_KEEP = [
    "TRACTFIPS", "COUNTY", "POPULATION", "BUILDVALUE", "AREA", "RISK_SCORE", "EAL_VALT",
    "IFLD_AFREQ", "IFLD_EXPB", "IFLD_EALB", "IFLD_EALT", "IFLD_EALS", "IFLD_EALR",
    "IFLD_ALRB", "IFLD_ALR_NPCTL", "IFLD_RISKV", "IFLD_RISKS", "IFLD_RISKR",
    "CFLD_AFREQ", "CFLD_EXPB", "CFLD_EALB", "CFLD_EALT", "CFLD_EALS", "CFLD_EALR",
    "CFLD_ALRB", "CFLD_ALR_NPCTL", "CFLD_RISKV", "CFLD_RISKS", "CFLD_RISKR",
    "SOVI_SCORE", "RESL_SCORE",
]


def load_tracts() -> pd.DataFrame:
    nri = pd.read_csv(NRI_CSV, dtype={c: str for c in NRI_STR}, low_memory=False)
    assert nri["TRACTFIPS"].str.fullmatch(r"\d{11}").all()
    assert nri["TRACTFIPS"].is_unique
    nri = nri[[c for c in NRI_KEEP if c in nri.columns]].rename(columns={"TRACTFIPS": "tract_fips"})

    acs = pd.read_csv(ACS_CSV, dtype=str)
    for c in ["B19013_E001", "B01003_E001"]:
        acs[c] = pd.to_numeric(acs[c], errors="coerce")
    # ACS jam values (negative sentinels like -666666666) -> NaN
    acs.loc[acs["B19013_E001"] < 0, "B19013_E001"] = np.nan
    acs = acs.rename(columns={"B19013_E001": "acs_median_hh_income",
                              "B01003_E001": "acs_total_pop"})[
        ["tract_fips", "acs_median_hh_income", "acs_total_pop"]]
    print(f"NRI tracts {len(nri):,}; ACS tracts {len(acs):,}")
    t = nri.merge(acs, on="tract_fips", how="outer", indicator="nri_acs")
    print(f"NRI x ACS tract merge:\n{t['nri_acs'].value_counts().to_string()}")
    only_acs = t[t["nri_acs"] == "right_only"]
    print(f"ACS-only tracts (not in NRI): {len(only_acs)}; tract codes:\n"
          f"{only_acs[['tract_fips', 'acs_total_pop', 'acs_median_hh_income']].to_string(index=False)}")
    return t


def main() -> None:
    hm = pd.read_parquet(PROC / "hmda_ca_2024_clean.parquet")
    assert hm["census_tract"].dropna().str.fullmatch(r"\d{11}").all()
    tracts = load_tracts()
    tracts.to_parquet(PROC / "tracts.parquet", index=False)
    nri_set = set(tracts.loc[tracts["nri_acs"] != "right_only", "tract_fips"])
    acs_set = set(tracts.loc[tracts["nri_acs"] != "left_only", "tract_fips"])

    hm["nri_match"] = hm["census_tract"].isin(nri_set)
    j = hm.merge(tracts.drop(columns="nri_acs"), left_on="census_tract",
                 right_on="tract_fips", how="left")
    assert len(j) == len(hm), "join changed row count (duplicate tract keys?)"

    n_rows = len(hm)
    n_rows_tract = hm["census_tract"].notna().sum()
    n_rows_match = int(hm["nri_match"].sum())
    ut = hm["census_tract"].dropna().unique()
    ut_match = [t for t in ut if t in nri_set]
    rows = [
        {"level": "applications", "metric": "total", "value": n_rows},
        {"level": "applications", "metric": "with valid 11-digit tract", "value": int(n_rows_tract)},
        {"level": "applications", "metric": "matched to NRI tract", "value": n_rows_match},
        {"level": "applications", "metric": "match rate (of total)", "value": n_rows_match / n_rows},
        {"level": "applications", "metric": "match rate (of valid tract)", "value": n_rows_match / n_rows_tract},
        {"level": "applications", "metric": "denied: match rate (of total)",
         "value": hm.loc[hm.denied == 1, "nri_match"].mean()},
        {"level": "tracts", "metric": "unique tracts in HMDA", "value": len(ut)},
        {"level": "tracts", "metric": "unique tracts matched to NRI", "value": len(ut_match)},
        {"level": "tracts", "metric": "match rate", "value": len(ut_match) / len(ut)},
        {"level": "tracts", "metric": "NRI CA tracts with zero sample applications",
         "value": len(nri_set - set(ut))},
        {"level": "applications", "metric": "matched to ACS tract",
         "value": int(hm["census_tract"].isin(acs_set).sum())},
    ]
    mr = pd.DataFrame(rows)
    print("\nJoin match rate:\n" + mr.to_string(index=False))
    mr.to_csv(TABLES / "join_match_rate.csv", index=False)

    um = (hm[hm["census_tract"].notna() & ~hm["nri_match"]]
          .groupby("census_tract").agg(n_apps=("denied", "size"),
                                       tract_population_hmda=("tract_population", "first"))
          .reset_index())
    um["in_acs"] = um["census_tract"].isin(acs_set)
    um.to_csv(TABLES / "join_unmatched_tracts.csv", index=False)
    print(f"\nUnmatched valid tracts: {len(um)}\n{um.to_string(index=False)}")

    # Tracts in NRI with no applications: pattern check
    nz = tracts[tracts["tract_fips"].isin(nri_set - set(ut))]
    print(f"\nNRI tracts with no sample applications: {len(nz)}; "
          f"POPULATION==0: {(nz['POPULATION'] == 0).sum()}; "
          f"tract code 99xxxx (water): {nz['tract_fips'].str[5:7].eq('99').sum()}; "
          f"median POPULATION {nz['POPULATION'].median():.0f}")

    rate = n_rows_match / n_rows
    if rate < 0.95:
        raise SystemExit(f"STOP: application match rate {rate:.4f} < 0.95")
    j.to_parquet(PROC / "hmda_nri_joined.parquet", index=False)
    print(f"\nWrote joined file: {j.shape}")


if __name__ == "__main__":
    main()
