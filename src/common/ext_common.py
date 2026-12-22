"""Shared helpers for the three extensions (pricing, Florida, 2023 storms).

The goal is to reuse the main paper's code, not rewrite it:
  - prep_hmda()      turns raw HMDA text columns into the variables the models use
                     (same conversions as src/1_data/clean_hmda.py)
  - add_controls()   adds the control variables (same as build_frame in src/3_models/denial_models.py)
  - flood_groups()   puts tracts into flood-risk groups (same rule as src/common/week2_common.py)

check_against_main_sample() confirms these give exactly the main paper's California
2024 data, so the extensions are built the same way as the main results.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from hmda_codes import DENIAL_REASON_SHORT, DTI_LEVELS
from week2_common import QLAB

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "data" / "raw" / "extensions"
ACS = ROOT / "data" / "raw" / "acs"
CLTV_EDGES = [-np.inf, 60, 80, 90, 95, 100, np.inf]
CLTV_LABS = ["<=60", "60-80", "80-90", "90-95", "95-100", ">100"]


def num(s: pd.Series) -> pd.Series:
    """Text -> number. 'NA', 'Exempt' and blanks become missing."""
    return pd.to_numeric(s, errors="coerce")


def prep_hmda(raw: pd.DataFrame, state_fips: str) -> pd.DataFrame:
    """Raw HMDA text columns -> model variables (one row per application)."""
    d = pd.DataFrame(index=raw.index)
    d["year"] = raw["activity_year"].astype(int)
    d["lei"] = raw["lei"]
    d["action_taken"] = raw["action_taken"].astype(int)
    d["denied"] = (d["action_taken"] == 3).astype(np.int8)
    tract = raw["census_tract"]
    d["census_tract"] = tract.where(tract.str.fullmatch(r"\d{11}") & tract.str.startswith(state_fips))
    d["county_code"] = raw["county_code"].where(raw["county_code"].str.fullmatch(r"\d{5}"))
    d["loan_type"] = raw["loan_type"].astype(str)
    d["income_usd"] = num(raw["income"]) * 1000          # HMDA reports income in $ thousands
    d["loan_amount"] = num(raw["loan_amount"])
    d["property_value"] = num(raw["property_value"])
    d["cltv"] = num(raw["loan_to_value_ratio"])
    d["rate_spread"] = num(raw["rate_spread"])
    d["rate_spread_raw"] = raw["rate_spread"]             # kept to count 'NA' vs 'Exempt'
    dti = raw["debt_to_income_ratio"]
    d["dti_cat"] = pd.Categorical(dti.where(dti.isin(DTI_LEVELS)), categories=DTI_LEVELS, ordered=True)
    codes = raw[[f"denial_reason-{i}" for i in range(1, 5)]].apply(pd.to_numeric, errors="coerce")
    for k, short in DENIAL_REASON_SHORT.items():
        d[f"reason_{short}"] = (codes == k).any(axis=1).astype(np.int8)
    d["n_reasons"] = codes.isin(list(DENIAL_REASON_SHORT)).sum(axis=1).astype(np.int8)
    return d


def load_acs_tracts(state_fips: str) -> pd.DataFrame:
    """ACS 2023 5-year tract median household income and population for one state."""
    out = []
    for table, col, name in [("b19013", "B19013_E001", "acs_median_hh_income"),
                             ("b01003", "B01003_E001", "acs_total_pop")]:
        x = pd.read_csv(ACS / f"acsdt5y2023-{table}.dat", sep="|", dtype=str, usecols=["GEO_ID", col])
        x = x[x["GEO_ID"].str.startswith("1400000US" + state_fips)]
        x["tract_fips"] = x["GEO_ID"].str.replace("1400000US", "", regex=False)
        v = pd.to_numeric(x[col], errors="coerce")
        x[name] = v.where(v >= 0)                         # negative numbers are Census "no data" codes
        out.append(x.set_index("tract_fips")[[name]])
    return out[0].join(out[1], how="outer").reset_index()


def flood_groups(t: pd.DataFrame) -> pd.DataFrame:
    """Flood-risk groups over the tracts in `t` (same rule as the main paper)."""
    t = t.copy()
    t["CFLD_ALRB0"] = t["CFLD_ALRB"].fillna(0.0)          # no coastal risk -> 0
    t["FLD_ALRB_COMBINED"] = t["IFLD_ALRB"] + t["CFLD_ALRB0"]
    t["grp_inland"] = pd.qcut(t["IFLD_ALRB"], 5, labels=QLAB).astype(str)
    t["grp_combined"] = pd.qcut(t["FLD_ALRB_COMBINED"], 5, labels=QLAB).astype(str)
    pos = t["CFLD_ALRB0"] > 0
    t["grp_coastal"] = "None"
    t.loc[pos, "grp_coastal"] = pd.qcut(t.loc[pos, "CFLD_ALRB0"], 5, labels=QLAB).astype(str)
    return t


def add_controls(d: pd.DataFrame, tracts: pd.DataFrame) -> pd.DataFrame:
    """Control variables, exactly as build_frame() in src/3_models/denial_models.py."""
    d = d.copy()
    for m, col in {"inland": "IFLD_ALRB", "coastal": "CFLD_ALRB0", "combined": "FLD_ALRB_COMBINED"}.items():
        mu, sd = tracts[col].mean(), tracts[col].std(ddof=0)
        d["z_" + m] = (d[col] - mu) / sd
        d["sd_" + m] = sd
    inc = d["income_usd"]
    ok = inc > 0
    d["inc_missing"] = inc.isna().astype(float)
    d["inc_nonpos"] = (inc <= 0).astype(float)
    d["log_inc"] = np.where(ok, np.log(inc.where(ok)), np.nan)
    d["log_loan"] = np.log(d["loan_amount"])
    d["pv_missing"] = d["property_value"].isna().astype(float)
    d["log_pv"] = np.log(d["property_value"])
    d["cltv_bin"] = pd.cut(d["cltv"], CLTV_EDGES, labels=CLTV_LABS, right=True).astype(str)
    d.loc[d["cltv"].isna(), "cltv_bin"] = "missing"
    d["dti"] = d["dti_cat"].astype(str).where(d["dti_cat"].notna(), "missing")
    d["tinc_missing"] = d["acs_median_hh_income"].isna().astype(float)
    d["log_tinc"] = np.log(d["acs_median_hh_income"])
    d["log_tpop"] = np.log(d["acs_total_pop"])
    d["complete"] = (d["property_value"].notna() & d["cltv"].notna() & d["dti_cat"].notna()
                     & ok & d["acs_median_hh_income"].notna())
    # reason outcomes, as in src/3_models/reason_models.py
    for r in ["collateral", "insufficient_cash", "credit_history", "dti"]:
        d["rate_" + r] = ((d["denied"] == 1) & (d["reason_" + r] == 1)).astype(float)
        d["share_" + r] = d["reason_" + r].astype(float)
    d["has_reason"] = (d["denied"] == 1) & (d["n_reasons"] > 0)
    return d


def build_state_frame(raw: pd.DataFrame, nri: pd.DataFrame, state_fips: str):
    """HMDA + NRI tracts + ACS -> model frame. Returns (frame, tracts, match table)."""
    d = prep_hmda(raw, state_fips)
    t = flood_groups(nri.rename(columns={"TRACTFIPS": "tract_fips"}))
    t["county_fips"] = t["tract_fips"].str[:5]
    t = t.merge(load_acs_tracts(state_fips), on="tract_fips", how="left")
    keep = ["tract_fips", "county_fips", "IFLD_ALRB", "CFLD_ALRB0", "FLD_ALRB_COMBINED",
            "grp_inland", "grp_coastal", "grp_combined", "acs_median_hh_income", "acs_total_pop"]
    j = d.merge(t[keep], left_on="census_tract", right_on="tract_fips", how="left", validate="m:1")
    matched = j["tract_fips"].notna()
    match = pd.DataFrame([
        {"metric": "applications", "value": len(j)},
        {"metric": "with valid tract", "value": int(j["census_tract"].notna().sum())},
        {"metric": "matched to NRI tract", "value": int(matched.sum())},
        {"metric": "match rate", "value": matched.mean()},
        {"metric": "NRI tracts", "value": len(t)},
    ])
    j = j[matched].reset_index(drop=True)
    return add_controls(j, t), t, match


def ols(sub: pd.DataFrame, y_col: str, D: pd.DataFrame, fe: list[str], cluster_col: str,
        terms: dict[str, list[tuple[str, float]]]) -> pd.DataFrame:
    """Linear regression with fixed effects and clustered standard errors.

    D      : regular columns (must include a constant column 'const').
    fe     : columns to turn into fixed-effect dummies (e.g. county, lender).
    terms  : results to report, each a weighted sum of coefficients,
             e.g. {"Q5 vs Q1": [("Q5", 1), ("Q1", -1)]}.
    Uses the main paper's estimator (fit_lpm + cluster_vcov from src/3_models/denial_models.py).
    """
    import scipy.sparse as sp
    from scipy.stats import norm
    from denial_models import cluster_vcov, fe_matrix, fit_lpm

    blocks, names, seen = [sp.csr_matrix(D.to_numpy(float))], list(D.columns), set()
    for f in fe:
        M, nm = fe_matrix(sub[f])
        M = M.tocsc()
        cols = []
        for j in range(M.shape[1]):  # drop an FE dummy identical to an earlier one (avoids a singular matrix)
            key = hash(M.indices[M.indptr[j]:M.indptr[j + 1]].tobytes())
            if key not in seen:
                seen.add(key)
                cols.append(j)
        blocks.append(M[:, cols].tocsr())
        names += [nm[j] for j in cols]
    X = sp.hstack(blocks, format="csr")
    y = sub[y_col].to_numpy(float)
    b, XtX_inv, resid = fit_lpm(X, y)
    V, G = cluster_vcov(X, resid, XtX_inv, sub[cluster_col].to_numpy())
    rows = []
    for label, weights in terms.items():
        w = np.zeros(X.shape[1])
        for col, wt in weights:
            w[names.index(col)] = wt
        est, se = float(w @ b), float(np.sqrt(w @ V @ w))
        rows.append(dict(term=label, estimate=est, se=se, ci_low=est - norm.ppf(0.975) * se, ci_high=est + norm.ppf(0.975) * se,
                         p_value=2 * norm.sf(abs(est / se)), N=len(y), n_clusters=G, n_params=X.shape[1]))
    return pd.DataFrame(rows)


def check_against_main_sample() -> None:
    """Rebuild CA 2024 with these helpers and compare with the main paper's frame."""
    from reason_models import frame as build_frame  # build_frame() + reason columns
    from ext_download import filter_hmda
    raw, _ = filter_hmda(ROOT / "data/raw/hmda/hmda_ca_2024_all.csv", "CA 2024 check")
    nri = pd.read_csv(ROOT / "data/raw/nri/nri_census_tracts_CA_v1.20.csv", dtype={"TRACTFIPS": str},
                      low_memory=False)
    mine, _, _ = build_state_frame(raw, nri, "06")
    main = build_frame()
    assert len(mine) == len(main), (len(mine), len(main))
    for c in ["lei", "census_tract", "denied", "grp_inland", "grp_coastal", "cltv_bin", "dti",
              "rate_collateral", "has_reason"]:
        assert (mine[c].astype(str).values == main[c].astype(str).values).all(), c
    for c in ["log_inc", "log_loan", "log_pv", "log_tinc", "log_tpop", "z_inland", "z_coastal"]:
        assert np.allclose(mine[c], main[c], equal_nan=True, rtol=1e-12), c
    print(f"CHECK PASS: helpers rebuild the main CA 2024 frame exactly ({len(mine):,} applications)")
