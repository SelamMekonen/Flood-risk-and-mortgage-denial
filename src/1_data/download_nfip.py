"""Week 2 downloads (new; does not touch Week 1 raw files).

- OpenFEMA NFIP Redacted Claims v3  (dataset `NfipClaims`;  the old `FimaNfipClaims`
  name now 404s), California (`state eq 'CA'`), all years; filtered to 2000-2024 later.
- OpenFEMA NFIP Redacted Policies v3 (dataset `NfipPolicies`), California, only policy
  terms that overlap the HMDA year: policyEffectiveDate <= 2024-12-31 and
  policyTerminationDate > 2024-01-01. The in-force snapshot is chosen in nfip.py.
- OpenFEMA NFIP Residential Penetration Rates (county-level, official) for validation.
- ACS 2019-2023 5-year B25001 (housing units), tract, Census table-based Summary File.

Both NFIP files carry `censusGeoid`, a 12-character census BLOCK GROUP code; the tract
is its first 11 characters. Vintage is not documented; nfip.py tests it empirically.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
API = "https://www.fema.gov/api/open"

CLAIM_FIELDS = [
    "id", "state", "countyCode", "censusGeoid", "reportedZipCode", "yearOfLoss", "dateOfLoss",
    "occupancyType", "primaryResidenceIndicator", "policyCount", "causeOfDamage", "ratedFloodZone",
    "amountPaidOnBuildingClaim", "amountPaidOnContentsClaim",
    "amountPaidOnIncreasedCostOfComplianceClaim", "netBuildingPaymentAmount",
    "netContentsPaymentAmount", "netIccPaymentAmount", "buildingDamageAmount",
]
POLICY_FIELDS = [
    "id", "propertyState", "censusGeoid", "reportedZipCode", "policyEffectiveDate",
    "policyTerminationDate", "cancellationDateOfFloodPolicy", "policyCount", "occupancyType",
    "primaryResidenceIndicator", "ratedFloodZone", "totalBuildingInsuranceCoverage",
    "endorsementEffectiveDate",
]


def page_all(dataset: str, version: int, flt: str, fields: list[str], dest: Path,
             top: int = 10000, order: bool = True) -> pd.DataFrame:
    if dest.exists():
        df = pd.read_parquet(dest)
        print(f"[{dataset}] {dest.name} exists: {len(df):,} rows")
        return df
    url = f"{API}/v{version}/{dataset}"
    first = requests.get(url, params={"$filter": flt, "$top": 1, "$count": "true"}, timeout=120).json()
    total = first["metadata"]["count"]
    print(f"[{dataset}] server count for filter: {total:,}")
    frames, skip = [], 0
    while skip < total:
        for attempt in range(5):
            try:
                prm = {"$filter": flt, "$select": ",".join(fields), "$top": top, "$skip": skip}
                if order:  # $orderby=id makes the server 503 on large policy queries; see order=False
                    prm["$orderby"] = "id"
                r = requests.get(url, params=prm, timeout=300)
                r.raise_for_status()
                rows = r.json()[dataset]
                break
            except Exception as e:  # noqa: BLE001
                print(f"  retry {attempt + 1} at skip={skip}: {e}")
                time.sleep(5 * (attempt + 1))
        else:
            raise RuntimeError(f"failed at skip={skip}")
        frames.append(pd.DataFrame(rows, columns=fields))
        skip += top
        if not order or (skip // top) % 20 == 0:
            print(f"  {min(skip, total):,}/{total:,}")
    df = pd.concat(frames, ignore_index=True)
    if len(df) != total:
        raise RuntimeError(f"[{dataset}] fetched {len(df):,} != server count {total:,}")
    if df["id"].duplicated().any():
        raise RuntimeError(f"[{dataset}] duplicate ids after paging")
    for c in ["censusGeoid", "countyCode", "reportedZipCode"]:
        if c in df:
            df[c] = df[c].astype("string")
    df.to_parquet(dest, index=False)
    print(f"[{dataset}] wrote {dest.name}: {len(df):,} rows")
    return df


def download_claims() -> None:
    d = RAW / "nfip"
    d.mkdir(parents=True, exist_ok=True)
    page_all("NfipClaims", 3, "state eq 'CA'", CLAIM_FIELDS, d / "nfip_claims_v3_CA.parquet")


def download_policies() -> None:
    d = RAW / "nfip"
    d.mkdir(parents=True, exist_ok=True)
    flt = ("propertyState eq 'CA' and policyEffectiveDate le '2024-12-31T23:59:59.000Z' "
           "and policyTerminationDate gt '2024-01-01T00:00:00.000Z'")
    page_all("NfipPolicies", 3, flt, POLICY_FIELDS, d / "nfip_policies_v3_CA_2024terms.parquet")


def download_policies_inforce() -> None:
    """Narrower request (the full-2024 request above failed with 503s/timeouts):
    only terms in force on the take-up snapshot date 2024-07-01."""
    d = RAW / "nfip"
    d.mkdir(parents=True, exist_ok=True)
    flt = ("propertyState eq 'CA' and policyEffectiveDate le '2024-07-01T00:00:00.000Z' "
           "and policyTerminationDate gt '2024-07-01T00:00:00.000Z'")
    # Unsorted paging (sorted requests 503). Completeness is still enforced by page_all:
    # row count must equal the server count and ids must be unique.
    page_all("NfipPolicies", 3, flt, POLICY_FIELDS, d / "nfip_policies_v3_CA_inforce_20240701.parquet",
             order=False)


def download_penetration() -> None:
    d = RAW / "nfip"
    d.mkdir(parents=True, exist_ok=True)
    dest = d / "nfip_residential_penetration_rates.csv"
    if not dest.exists():
        r = requests.get(f"{API}/v1/NfipResidentialPenetrationRates", params={"$top": 10000}, timeout=120)
        r.raise_for_status()
        pd.DataFrame(r.json()["NfipResidentialPenetrationRates"]).to_csv(dest, index=False)
    print(f"[penetration] {dest.name}: {len(pd.read_csv(dest)):,} rows")


def download_housing_units() -> None:
    d = RAW / "acs"
    dest = d / "acsdt5y2023-b25001.dat"
    if not dest.exists():
        url = ("https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/"
               "data/5YRData/acsdt5y2023-b25001.dat")
        with requests.get(url, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(dest, "wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
    x = pd.read_csv(dest, sep="|", dtype=str)
    ca = x[x["GEO_ID"].str.startswith("1400000US06")]
    print(f"[acs] B25001: {len(ca):,} CA tract rows; cols {list(x.columns)}")


def _fetch(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"[fetch] {dest.name} exists")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)
    print(f"[fetch] wrote {dest.name}")


def download_census_rel() -> None:
    """Census tract relationship files used to put NFIP codes on 2020 tracts (nfip_measures.py)."""
    base = "https://www2.census.gov/geo/docs/maps-data/data"
    _fetch(f"{base}/rel2020/tract/tab20_tract20_tract10_st06.txt", RAW / "census_rel" / "tab20_tract20_tract10_st06.txt")
    _fetch(f"{base}/rel/trf_txt/ca06trf.txt", RAW / "census_rel" / "ca06trf.txt")


def download_acs_age() -> None:
    """ACS 2019-2023 B25034 (year structure built) and B25035 (median year built), for collateral_age_check.py."""
    base = "https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/data/5YRData"
    for t in ["b25034", "b25035"]:
        _fetch(f"{base}/acsdt5y2023-{t}.dat", RAW / "acs" / f"acsdt5y2023-{t}.dat")


if __name__ == "__main__":
    steps = {"claims": download_claims, "policies": download_policies,
             "policies_inforce": download_policies_inforce,
             "census_rel": download_census_rel, "acs_age": download_acs_age,
             "penetration": download_penetration, "housing": download_housing_units}
    for s in sys.argv[1:] or list(steps):
        steps[s]()
