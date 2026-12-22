"""Downloads for the three extensions (pricing, Florida, 2023 storms).

What it downloads
  1. HMDA applications for Florida 2024 and California 2022 and 2023.
  2. FEMA National Risk Index (NRI) census tracts for Florida.
  3. FEMA disaster declarations for the two 2023 California winter-storm disasters.

Disk space is tight, so the HMDA files are NOT saved whole. Each file is read in
chunks straight from the CFPB website, and only the rows in our sample (same rules
as the California 2024 sample) are kept. The number of rows dropped by each rule is
saved next to the data so nothing is hidden.

Usage:  python ext_download.py            (everything)
        python ext_download.py hmda nri storms
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "extensions"
HMDA_API = "https://ffiec.cfpb.gov/v2/data-browser-api/view/csv?states={st}&years={yr}"
NRI_LAYER = ("https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/"
             "National_Risk_Index_Census_Tracts/FeatureServer/0/query")
FEMA_DECL = "https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries"

# Columns we need from HMDA (a short list keeps the files small).
HMDA_COLS = [
    "activity_year", "lei", "state_code", "county_code", "census_tract", "action_taken",
    "loan_type", "loan_purpose", "lien_status", "occupancy_type", "construction_method",
    "total_units", "loan_amount", "loan_to_value_ratio", "property_value", "income",
    "debt_to_income_ratio", "interest_rate", "rate_spread",
    "denial_reason-1", "denial_reason-2", "denial_reason-3", "denial_reason-4",
]

# The sample rules, in order. Identical to src/1_data/clean_hmda.py.
SAMPLE_RULES = [
    ("action_taken in {1,2,3}", lambda d: d["action_taken"].isin(["1", "2", "3"])),
    ("loan_purpose == 1 (home purchase)", lambda d: d["loan_purpose"] == "1"),
    ("lien_status == 1 (first lien)", lambda d: d["lien_status"] == "1"),
    ("occupancy_type == 1 (principal residence)", lambda d: d["occupancy_type"] == "1"),
    ("construction_method == 1 (site-built)", lambda d: d["construction_method"] == "1"),
    ("total_units in {1,2,3,4}", lambda d: d["total_units"].isin(["1", "2", "3", "4"])),
]


def filter_hmda(source, label: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read HMDA (a URL or a local file) in chunks and keep only sample rows.

    Returns the kept rows and a table of how many rows each rule removed.
    """
    counts = [0] * (len(SAMPLE_RULES) + 1)
    kept = []
    reader = pd.read_csv(source, usecols=HMDA_COLS, dtype=str, keep_default_na=False,
                         na_values=[], chunksize=250_000)
    for i, chunk in enumerate(reader):
        counts[0] += len(chunk)
        keep = pd.Series(True, index=chunk.index)
        for k, (_, rule) in enumerate(SAMPLE_RULES, start=1):
            keep &= rule(chunk)
            counts[k] += int(keep.sum())
        kept.append(chunk[keep])
        print(f"  [{label}] chunk {i + 1}: {counts[0]:,} rows read, {counts[-1]:,} kept", flush=True)
    out = pd.concat(kept, ignore_index=True)
    steps = ["raw rows"] + [name for name, _ in SAMPLE_RULES]
    wf = pd.DataFrame({"step": steps, "rows_remaining": counts})
    wf["rows_dropped"] = (-wf["rows_remaining"].diff()).fillna(0).astype(int)
    return out, wf


def download_hmda() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for st, yr in [("FL", 2024), ("CA", 2022), ("CA", 2023)]:
        dest = RAW / f"hmda_{st.lower()}_{yr}_sample.parquet"
        if dest.exists():
            print(f"[hmda] {dest.name} exists, skipping")
            continue
        print(f"[hmda] downloading {st} {yr} (streamed, filtered) ...", flush=True)
        df, wf = filter_hmda(HMDA_API.format(st=st, yr=yr), f"{st} {yr}")
        assert (df["state_code"] == st).all() and (df["activity_year"] == str(yr)).all()
        df.to_parquet(dest, index=False)
        wf.to_csv(RAW / f"hmda_{st.lower()}_{yr}_waterfall.csv", index=False)
        print(f"[hmda] wrote {dest.name}: {len(df):,} rows\n{wf.to_string(index=False)}")


def download_nri_fl() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    dest = RAW / "nri_census_tracts_FL_v1.20.csv"
    if dest.exists():
        print(f"[nri] {dest.name} exists, skipping")
        return
    rows, offset = [], 0
    while True:
        js = requests.get(NRI_LAYER, timeout=300, params={
            "where": "STATEFIPS='12'", "outFields": "*", "returnGeometry": "false",
            "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": 2000,
            "f": "json"}).json()
        feats = [f["attributes"] for f in js["features"]]
        rows += feats
        print(f"[nri] fetched {len(rows):,} FL tracts", flush=True)
        if not js.get("exceededTransferLimit") and len(feats) < 2000:
            break
        offset += len(feats)
    server_count = requests.get(NRI_LAYER, timeout=60, params={
        "where": "STATEFIPS='12'", "returnCountOnly": "true", "f": "json"}).json()["count"]
    assert server_count == len(rows), (server_count, len(rows))
    pd.DataFrame(rows).to_csv(dest, index=False)
    print(f"[nri] wrote {dest.name}: {len(rows):,} tracts (server count {server_count:,})")


def download_storms() -> None:
    """FEMA declarations for DR-4683 and DR-4699 (California winter storms, 2022-23)."""
    RAW.mkdir(parents=True, exist_ok=True)
    dest = RAW / "fema_declarations_CA_DR4683_DR4699.csv"
    params = {"$filter": "state eq 'CA' and (disasterNumber eq 4683 or disasterNumber eq 4699)",
              "$top": 1000}
    js = requests.get(FEMA_DECL, params=params, timeout=120).json()
    df = pd.DataFrame(js["DisasterDeclarationsSummaries"])
    df.to_csv(dest, index=False)
    print(f"[storms] wrote {dest.name}: {len(df)} county-disaster rows")


if __name__ == "__main__":
    steps = {"hmda": download_hmda, "nri": download_nri_fl, "storms": download_storms}
    for name in sys.argv[1:] or ["storms", "nri", "hmda"]:
        steps[name]()
