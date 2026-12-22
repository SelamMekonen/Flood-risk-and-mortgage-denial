"""Clean CA 2024 HMDA LAR to the paper's sample definition.

Sample: action_taken in {1,2,3}; home purchase; first lien; principal residence;
site-built; 1-4 units. Outcome: denied = (action_taken == 3).

Every column is read as string first so nothing (especially census_tract) is
silently coerced; numeric columns are converted explicitly afterwards.

Output: data/processed/hmda_ca_2024_clean.parquet
        output/tables/hmda_waterfall.csv
        output/tables/hmda_missingness_by_outcome.csv
        output/tables/hmda_denial_reason_codebook.csv
        output/tables/hmda_dti_distribution.csv
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from hmda_codes import DENIAL_REASON, DENIAL_REASON_SHORT, DTI_LEVELS

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "hmda" / "hmda_ca_2024_all.csv"
OUT = ROOT / "data" / "processed" / "hmda_ca_2024_clean.parquet"
TABLES = ROOT / "output" / "tables"

USECOLS = [
    "activity_year", "lei", "derived_msa-md", "state_code", "county_code", "census_tract",
    "conforming_loan_limit", "derived_loan_product_type", "derived_dwelling_category",
    "derived_ethnicity", "derived_race", "derived_sex", "action_taken", "purchaser_type",
    "preapproval", "loan_type", "loan_purpose", "lien_status", "reverse_mortgage",
    "open-end_line_of_credit", "business_or_commercial_purpose", "loan_amount",
    "loan_to_value_ratio", "interest_rate", "property_value", "construction_method",
    "occupancy_type", "total_units", "income", "debt_to_income_ratio", "applicant_age",
    "applicant_credit_score_type", "aus-1",
    "denial_reason-1", "denial_reason-2", "denial_reason-3", "denial_reason-4",
    "tract_population", "tract_minority_population_percent",
    "ffiec_msa_md_median_family_income", "tract_to_msa_income_percentage",
    "tract_owner_occupied_units", "tract_one_to_four_family_homes",
    "tract_median_age_of_housing_units",
]

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 30)


def vc(s: pd.Series, n: int = 15) -> str:
    return s.value_counts(dropna=False).head(n).to_string()


def to_num(s: pd.Series) -> pd.Series:
    """Convert to float; 'NA', 'Exempt', '' -> NaN. Reports any other non-numeric tokens."""
    out = pd.to_numeric(s, errors="coerce")
    bad = s[out.isna() & s.notna()]
    tokens = bad.value_counts()
    unexpected = tokens[~tokens.index.isin(["NA", "Exempt", ""])]
    if len(unexpected):
        print(f"    WARNING {s.name}: unexpected non-numeric tokens:\n{unexpected.head(10)}")
    return out


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(RAW, usecols=USECOLS, dtype=str, keep_default_na=False, na_values=[])
    print(f"Raw shape: {df.shape}")
    assert (df["state_code"] == "CA").all(), df["state_code"].value_counts()
    assert (df["activity_year"] == "2024").all()

    # ---- Raw distributions of filter columns (verifies what the API returned) ----
    for c in ["action_taken", "loan_purpose", "lien_status", "occupancy_type",
              "construction_method", "total_units"]:
        print(f"\n[raw] {c}:\n{vc(df[c])}")

    # ---- Waterfall ----
    steps = [
        ("raw CA 2024 LAR rows", None),
        ("action_taken in {1,2,3}", df["action_taken"].isin(["1", "2", "3"])),
        ("loan_purpose == 1 (home purchase)", df["loan_purpose"] == "1"),
        ("lien_status == 1 (first lien)", df["lien_status"] == "1"),
        ("occupancy_type == 1 (principal residence)", df["occupancy_type"] == "1"),
        ("construction_method == 1 (site-built)", df["construction_method"] == "1"),
        ("total_units in {1,2,3,4}", df["total_units"].isin(["1", "2", "3", "4"])),
    ]
    keep = pd.Series(True, index=df.index)
    wf = []
    for label, mask in steps:
        if mask is not None:
            keep &= mask
        n = int(keep.sum())
        wf.append({"step": label, "rows_remaining": n})
    wf = pd.DataFrame(wf)
    wf["rows_dropped"] = (-wf["rows_remaining"].diff()).fillna(0).astype(int)
    print("\nRow-count waterfall:\n" + wf.to_string(index=False))
    wf.to_csv(TABLES / "hmda_waterfall.csv", index=False)

    df = df[keep].copy()
    for c in ["action_taken", "loan_purpose", "lien_status", "occupancy_type",
              "construction_method", "total_units"]:
        print(f"[after filter] {c}: {sorted(df[c].unique())}")

    # ---- Outcome ----
    df["action_taken"] = df["action_taken"].astype(int)
    df["denied"] = (df["action_taken"] == 3).astype(np.int8)
    print(f"\naction_taken in sample:\n{vc(df['action_taken'])}")
    print(f"denial rate: {df['denied'].mean():.4f}  (n denied = {df['denied'].sum():,})")

    # ---- census_tract: keep as 11-char string ----
    ct = df["census_tract"]
    lens = ct.str.len().value_counts().sort_index()
    print(f"\ncensus_tract length distribution:\n{lens.to_string()}")
    valid_tract = ct.str.fullmatch(r"\d{11}")
    print(f"census_tract non-11-digit values:\n{vc(ct[~valid_tract], 10)}")
    df["census_tract"] = ct.where(valid_tract)  # 'NA' -> NaN, digits preserved as str
    assert df["census_tract"].dropna().str.startswith("06").all(), "non-CA tract FIPS"
    county_mismatch = (
        df["census_tract"].notna()
        & (df["census_tract"].str[:5] != df["county_code"])
    ).sum()
    print(f"tract prefix != county_code rows: {county_mismatch}")
    print(f"rows with missing tract: {(~valid_tract).sum():,} "
          f"({(~valid_tract).mean():.4%}); among denied: "
          f"{(~valid_tract)[df['denied'] == 1].mean():.4%}")

    # ---- Missingness by outcome, from raw tokens (NA vs Exempt kept distinct) ----
    rows = []
    for col in ["property_value", "loan_to_value_ratio", "debt_to_income_ratio", "income"]:
        for d, g in df.groupby("denied"):
            s = g[col]
            is_exempt = s.eq("Exempt")
            is_na = s.isin(["NA", ""])
            rows.append({"variable": col, "denied": d, "n": len(g),
                         "n_NA": int(is_na.sum()), "n_Exempt": int(is_exempt.sum()),
                         "pct_NA": is_na.mean(), "pct_Exempt": is_exempt.mean(),
                         "pct_missing_any": (is_na | is_exempt).mean()})
    any_miss = (df[["property_value", "loan_to_value_ratio"]].isin(["NA", "Exempt", ""])).any(axis=1)
    for d, g in any_miss.groupby(df["denied"]):
        rows.append({"variable": "property_value OR loan_to_value_ratio", "denied": d,
                     "n": len(g), "pct_missing_any": g.mean()})
    any_miss3 = (df[["property_value", "loan_to_value_ratio", "debt_to_income_ratio"]]
                 .isin(["NA", "Exempt", ""])).any(axis=1)
    for d, g in any_miss3.groupby(df["denied"]):
        rows.append({"variable": "property_value OR cltv OR dti", "denied": d,
                     "n": len(g), "pct_missing_any": g.mean()})
    miss = pd.DataFrame(rows)
    print(f"\nMissingness by outcome (raw tokens):\n{miss.to_string(index=False)}")
    miss.to_csv(TABLES / "hmda_missingness_by_outcome.csv", index=False)
    print("Share of all denied rows lost by complete-case on property_value+cltv: "
          f"{any_miss[df['denied'] == 1].mean():.4f}; on +dti: {any_miss3[df['denied'] == 1].mean():.4f}")

    # ---- Income (thousands of dollars) ----
    df["income_k"] = to_num(df["income"])
    df["income_usd"] = df["income_k"] * 1000
    print(f"\nincome (thousands) describe:\n{df['income_k'].describe().to_string()}")
    print(f"income <= 0: {(df['income_k'] <= 0).sum():,}; missing: {df['income_k'].isna().sum():,}")

    # ---- Other numerics ----
    for src, dst in [("loan_amount", "loan_amount"), ("property_value", "property_value"),
                     ("loan_to_value_ratio", "cltv"), ("interest_rate", "interest_rate"),
                     ("tract_population", "tract_population"),
                     ("tract_minority_population_percent", "tract_minority_pct"),
                     ("ffiec_msa_md_median_family_income", "msa_median_family_income"),
                     ("tract_to_msa_income_percentage", "tract_to_msa_income_pct"),
                     ("tract_owner_occupied_units", "tract_owner_occupied_units"),
                     ("tract_one_to_four_family_homes", "tract_one_to_four_family_homes"),
                     ("tract_median_age_of_housing_units", "tract_median_age_housing")]:
        converted = to_num(df[src].rename(src))
        if dst != src:
            df = df.drop(columns=src)
        df[dst] = converted
    # ---- DTI as ordered categorical ----
    dti_raw = df["debt_to_income_ratio"]
    print(f"\ndebt_to_income_ratio raw values:\n{vc(dti_raw, 40)}")
    unexpected = set(dti_raw.unique()) - set(DTI_LEVELS) - {"NA", "Exempt", ""}
    if unexpected:
        raise ValueError(f"Unexpected DTI tokens: {unexpected}")
    df["dti_cat"] = pd.Categorical(dti_raw.where(dti_raw.isin(DTI_LEVELS)),
                                   categories=DTI_LEVELS, ordered=True)
    pd.crosstab(df["dti_cat"], df["denied"], dropna=False, margins=True).rename(
        columns={0: "not_denied", 1: "denied"}
    ).to_csv(TABLES / "hmda_dti_distribution.csv")

    # ---- Denial reasons ----
    print("\nDenial-reason code -> label (FFIEC public LAR data dictionary):")
    for k, v in DENIAL_REASON.items():
        print(f"  {k:>2} = {v}")
    pd.DataFrame({"code": list(DENIAL_REASON), "label": list(DENIAL_REASON.values()),
                  "short": [DENIAL_REASON_SHORT.get(k, {1111: "exempt"}.get(k, "not_applicable"))
                            for k in DENIAL_REASON]}).to_csv(
        TABLES / "hmda_denial_reason_codebook.csv", index=False)

    dr_cols = [f"denial_reason-{i}" for i in range(1, 5)]
    for c in dr_cols:
        print(f"\n{c} by denied:\n{pd.crosstab(df[c], df['denied']).to_string()}")
    codes = df[dr_cols].apply(pd.to_numeric, errors="coerce")
    for k, short in DENIAL_REASON_SHORT.items():
        df[f"reason_{short}"] = (codes == k).any(axis=1).astype(np.int8)
    df["n_reasons"] = codes.isin(list(DENIAL_REASON_SHORT)).sum(axis=1).astype(np.int8)
    den = df[df["denied"] == 1]
    print(f"\nDenied rows with zero valid reasons: {(den['n_reasons'] == 0).sum():,}")
    print(f"Non-denied rows with any reason coded 1-9: {(df.loc[df['denied'] == 0, 'n_reasons'] > 0).sum():,}")
    print(f"n_reasons among denied:\n{vc(den['n_reasons'])}")

    df = df.rename(columns={"derived_msa-md": "derived_msa_md", "aus-1": "aus_1",
                            "open-end_line_of_credit": "open_end_line_of_credit",
                            **{c: c.replace("-", "_") for c in dr_cols}})
    for c in ["action_taken"]:
        df[c] = df[c].astype(np.int8)
    print(f"\nFinal clean shape: {df.shape}")
    print(f"census_tract dtype in output: {df['census_tract'].dtype}; sample {df['census_tract'].dropna().head(3).tolist()}")
    df.to_parquet(OUT, index=False)
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
