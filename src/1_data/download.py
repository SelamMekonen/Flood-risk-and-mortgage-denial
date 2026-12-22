"""Download raw inputs into data/raw/. Re-runnable; skips files that already exist.

Sources
-------
HMDA  : CFPB Data Browser API, CA 2024 LAR (all actions). The fully filtered URL
        is rejected by the API ("provide-two-or-less-filter-criteria"), so we pull
        states=CA&years=2024 and filter locally in src/1_data/clean_hmda.py.
NRI   : FEMA National Risk Index v1.20 (Dec 2025). hazards.fema.gov/nri/* now
        301-redirects to the RAPT page and the old static zip downloads are gone.
        We query FEMA's official ArcGIS feature service (owner FEMA_NationalRiskIndex,
        item 9da4eeb936544335a6db0cd7a8448a51) for STATEFIPS='06', all attributes,
        no geometry. Data dictionary / metadata / glossary items are also saved.
ACS   : 2023 ACS 5-year, B19013_001E (median household income) and B01003_001E
        (total population), all CA tracts, via api.census.gov.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

HMDA_URL = "https://ffiec.cfpb.gov/v2/data-browser-api/view/csv?states=CA&years=2024"
HMDA_FILTERED_URL = (
    "https://ffiec.cfpb.gov/v2/data-browser-api/view/csv?states=CA&years=2024"
    "&actions_taken=1,2,3&loan_purposes=1&lien_statuses=1&occupancy_types=1"
    "&construction_methods=1&total_units=1,2,3,4"
)
NRI_LAYER = (
    "https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/"
    "National_Risk_Index_Census_Tracts/FeatureServer/0"
)
NRI_DOC_ITEMS = {
    "NRIDataDictionary.csv": "4b9db412e99542029b3c37c37ad714bb",
    "NRI_metadata_December2025.pdf": "e77b087b362f42d68ddbdbcab1c29d00",
    "fema_nri_data-glossary_v1.20.pdf": "6835fa58ad5646878860145288c7cc39",
}
ACS_SF_BASE = (
    "https://www2.census.gov/programs-surveys/acs/summary_file/2023/table-based-SF/data/5YRData"
)
ACS_URL = (
    "https://api.census.gov/data/2023/acs/acs5"
    "?get=NAME,B19013_001E,B01003_001E&for=tract:*&in=state:06"
)


def _stream(url: str, dest: Path) -> None:
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)


def download_hmda() -> Path:
    d = RAW / "hmda"
    d.mkdir(parents=True, exist_ok=True)
    dest = d / "hmda_ca_2024_all.csv"
    # Record the filtered-URL rejection so the fallback is documented on every run.
    r = requests.get(HMDA_FILTERED_URL, timeout=60)
    print(f"[hmda] filtered URL -> HTTP {r.status_code}: {r.text[:200]}")
    if not dest.exists():
        print("[hmda] downloading unfiltered CA 2024 ...")
        _stream(HMDA_URL, dest)
    print(f"[hmda] {dest.name}: {dest.stat().st_size:,} bytes")
    return dest


def download_nri() -> Path:
    d = RAW / "nri"
    d.mkdir(parents=True, exist_ok=True)
    for name, item in NRI_DOC_ITEMS.items():
        p = d / name
        if not p.exists():
            _stream(f"https://www.arcgis.com/sharing/rest/content/items/{item}/data", p)
        print(f"[nri] {name}: {p.stat().st_size:,} bytes")

    dest = d / "nri_census_tracts_CA_v1.20.csv"
    if dest.exists():
        print(f"[nri] {dest.name} exists")
        return dest

    rows, offset, page = [], 0, 2000
    while True:
        params = {
            "where": "STATEFIPS='06'",
            "outFields": "*",
            "returnGeometry": "false",
            "orderByFields": "OBJECTID",
            "resultOffset": offset,
            "resultRecordCount": page,
            "f": "json",
        }
        r = requests.get(f"{NRI_LAYER}/query", params=params, timeout=300)
        r.raise_for_status()
        js = r.json()
        if "error" in js:
            raise RuntimeError(js["error"])
        feats = [f["attributes"] for f in js.get("features", [])]
        rows.extend(feats)
        print(f"[nri] fetched {len(feats)} (total {len(rows)})")
        if not js.get("exceededTransferLimit") and len(feats) < page:
            break
        offset += len(feats)

    cnt = requests.get(
        f"{NRI_LAYER}/query",
        params={"where": "STATEFIPS='06'", "returnCountOnly": "true", "f": "json"},
        timeout=60,
    ).json()["count"]
    if cnt != len(rows):
        raise RuntimeError(f"NRI count mismatch: server says {cnt}, fetched {len(rows)}")
    df = pd.DataFrame(rows)
    # String fields arrive as JSON strings, so TRACTFIPS leading zeros are preserved.
    assert df["TRACTFIPS"].map(type).eq(str).all(), "TRACTFIPS not string in JSON"
    df.to_csv(dest, index=False)
    print(f"[nri] wrote {dest.name}: {len(df):,} rows x {df.shape[1]} cols, server count {cnt:,}")
    return dest


def download_acs() -> Path:
    """2023 ACS 5-year tract estimates for CA.

    api.census.gov now rejects keyless requests (302 -> missing_key.html). If
    CENSUS_API_KEY is set we use the API; otherwise we use the Census Bureau's
    keyless table-based Summary File (same estimates), filtered to CA tracts
    (GEO_ID prefix '1400000US06').
    """
    import os

    d = RAW / "acs"
    d.mkdir(parents=True, exist_ok=True)
    dest = d / "acs5_2023_ca_tract.csv"
    if dest.exists():
        df = pd.read_csv(dest, dtype=str)
        print(f"[acs] {dest.name} exists: {len(df):,} rows")
        return dest

    key = os.environ.get("CENSUS_API_KEY")
    if key:
        r = requests.get(ACS_URL + f"&key={key}", timeout=120)
        r.raise_for_status()
        js = r.json()
        df = pd.DataFrame(js[1:], columns=js[0])
        df["tract_fips"] = df["state"] + df["county"] + df["tract"]
        df = df.rename(columns={"B19013_001E": "B19013_E001", "B01003_001E": "B01003_E001"})
        df = df[["tract_fips", "B19013_E001", "B01003_E001"]]
        source = "api"
    else:
        parts = []
        for t in ["b19013", "b01003"]:
            f = d / f"acsdt5y2023-{t}.dat"
            if not f.exists():
                _stream(f"{ACS_SF_BASE}/acsdt5y2023-{t}.dat", f)
            x = pd.read_csv(f, sep="|", dtype=str)
            x = x[x["GEO_ID"].str.startswith("1400000US06")].copy()
            x["tract_fips"] = x["GEO_ID"].str.replace("1400000US", "", regex=False)
            parts.append(x.drop(columns="GEO_ID").set_index("tract_fips"))
            print(f"[acs] {f.name}: {len(x):,} CA tract rows")
        df = parts[0].join(parts[1], how="outer").reset_index()
        source = "summary_file"
    assert df["tract_fips"].str.len().eq(11).all()
    df.to_csv(dest, index=False)
    print(f"[acs] wrote {dest.name} via {source}: {len(df):,} tracts; cols {list(df.columns)}")
    return dest


if __name__ == "__main__":
    which = sys.argv[1:] or ["hmda", "nri", "acs"]
    for w in which:
        {"hmda": download_hmda, "nri": download_nri, "acs": download_acs}[w]()
