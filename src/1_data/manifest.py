"""Write output/tables/data_sources.csv and output/tables/sample_summary.csv:
every source-level and sample-level number the paper cites that is not already
in another output table."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW, PROC, TABLES = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "output" / "tables"


def main() -> None:
    hm_raw = RAW / "hmda" / "hmda_ca_2024_all.csv"
    n_hmda_raw = sum(1 for _ in open(hm_raw, "rb")) - 1
    nri = pd.read_csv(RAW / "nri" / "nri_census_tracts_CA_v1.20.csv", usecols=["TRACTFIPS", "POPULATION", "CFLD_ALRB", "IFLD_ALRB", "IFLD_RISKR", "CFLD_RISKR"], dtype={"TRACTFIPS": str})
    acs = pd.read_csv(RAW / "acs" / "acs5_2023_ca_tract.csv", dtype=str)
    inc = pd.to_numeric(acs["B19013_E001"], errors="coerce")
    inc = inc.where(inc >= 0)  # Summary File uses negative sentinels (e.g. -666666666) for suppressed estimates
    rows = [
        ("HMDA", "source", "CFPB HMDA Data Browser API, states=CA&years=2024 (LAR, all actions)"),
        ("HMDA", "raw file bytes", hm_raw.stat().st_size),
        ("HMDA", "raw rows", n_hmda_raw),
        ("HMDA", "filtered API request", "rejected: provide-two-or-less-filter-criteria; filtered locally"),
        ("NRI", "source", "FEMA National Risk Index v1.20.0 (December 2025), census tracts, ArcGIS feature service item 9da4eeb936544335a6db0cd7a8448a51"),
        ("NRI", "CA tracts", len(nri)),
        ("NRI", "tract geography", "2021 TIGER/Line (2020 census tracts)"),
        ("NRI", "tracts with POPULATION == 0", int((nri["POPULATION"] == 0).sum())),
        ("NRI", "tracts with inland EAL rate > 0", int((nri["IFLD_ALRB"] > 0).sum())),
        ("NRI", "tracts with coastal = Not Applicable (non-coastal county)", int(nri["CFLD_ALRB"].isna().sum())),
        ("NRI", "tracts with coastal EAL rate == 0", int((nri["CFLD_ALRB"] == 0).sum())),
        ("NRI", "tracts with coastal EAL rate > 0", int((nri["CFLD_ALRB"] > 0).sum())),
        ("ACS", "source", "ACS 2019-2023 5-year, B19013 (median household income) and B01003 (total population), Census table-based Summary File (api.census.gov now requires a key)"),
        ("ACS", "CA tracts", len(acs)),
        ("ACS", "tracts with missing/suppressed median income", int(inc.isna().sum())),
        ("ACS", "NRI tracts with missing/suppressed ACS median income",
         int(inc[acs["tract_fips"].isin(set(nri["TRACTFIPS"]))].isna().sum())),
        ("ACS", "tracts in ACS but not NRI (all zero-population)", len(set(acs["tract_fips"]) - set(nri["TRACTFIPS"]))),
    ]
    pd.DataFrame(rows, columns=["source", "item", "value"]).to_csv(TABLES / "data_sources.csv", index=False)

    hm = pd.read_parquet(PROC / "hmda_ca_2024_clean.parquet")
    den = hm[hm["denied"] == 1]
    s = [
        ("applications", len(hm)),
        ("originated (action 1)", int((hm["action_taken"] == 1).sum())),
        ("approved not accepted (action 2)", int((hm["action_taken"] == 2).sum())),
        ("denied (action 3)", int(hm["denied"].sum())),
        ("denial rate", hm["denied"].mean()),
        ("applications with missing tract (NA)", int(hm["census_tract"].isna().sum())),
        ("denied with denial_reason_1 = 1111 Exempt (no reason reported)", int((den["denial_reason_1"] == "1111").sum())),
        ("denied with >=1 reported reason", int((den["n_reasons"] > 0).sum())),
        ("denied citing >1 reason", int((den["n_reasons"] > 1).sum())),
        ("income <= 0 (thousands)", int((hm["income_k"] <= 0).sum())),
        ("income missing", int(hm["income_k"].isna().sum())),
        ("median applicant income (USD)", hm["income_usd"].median()),
        ("median applicant income, denied (USD)", den["income_usd"].median()),
        ("median applicant income, not denied (USD)", hm.loc[hm["denied"] == 0, "income_usd"].median()),
    ]
    pd.DataFrame(s, columns=["item", "value"]).to_csv(TABLES / "sample_summary.csv", index=False)
    print(pd.DataFrame(rows, columns=["source", "item", "value"]).to_string(index=False))
    print(pd.DataFrame(s, columns=["item", "value"]).to_string(index=False))


if __name__ == "__main__":
    main()
