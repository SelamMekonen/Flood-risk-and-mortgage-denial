"""Extension E1: do lenders charge more in flood-risk tracts instead of denying?

Sample : California 2024 originated loans (action_taken = 1) with a reported rate spread.
Outcome: rate spread = loan APR minus the average prime offer rate, in basis points
         (100 basis points = 1 percentage point).
Models : linear regression, errors clustered by census tract.
         P1 = flood group only
         P2 = + all denial-model controls (incl. LTV and DTI) + county and lender fixed effects
Plan   : output/notes/extensions_prespec.md (section E1)

Outputs: output/tables/ext_pricing_models.csv
         output/tables/ext_pricing_sample.csv
"""
from __future__ import annotations

import pandas as pd

from denial_models import control_block, flood_block
from ext_common import ROOT, build_state_frame, ols
from ext_download import filter_hmda
from week2_common import QLAB, REFERENCE, TABLES

# 1. Build the California 2024 data exactly as in the main paper (checked in ext_common.py).
raw, _ = filter_hmda(ROOT / "data/raw/hmda/hmda_ca_2024_all.csv", "CA 2024")
nri = pd.read_csv(ROOT / "data/raw/nri/nri_census_tracts_CA_v1.20.csv", dtype={"TRACTFIPS": str},
                  low_memory=False)
d, _, _ = build_state_frame(raw, nri, "06")
assert len(d) == 243_952

# 2. Pricing sample: originated loans with a numeric rate spread.
orig = d[d["action_taken"] == 1]
d = orig[orig["rate_spread"].notna()].reset_index(drop=True)
d["spread_bps"] = d["rate_spread"] * 100
sample = pd.DataFrame([
    {"item": "matched applications", "value": 243_952},
    {"item": "originated loans", "value": len(orig)},
    {"item": "originated, rate spread 'NA'", "value": int((orig["rate_spread_raw"] == "NA").sum())},
    {"item": "originated, rate spread 'Exempt'", "value": int((orig["rate_spread_raw"] == "Exempt").sum())},
    {"item": "pricing sample (numeric rate spread)", "value": len(d)},
    {"item": "mean rate spread (bps)", "value": d["spread_bps"].mean()},
    {"item": "median rate spread (bps)", "value": d["spread_bps"].median()},
    {"item": "p1 rate spread (bps)", "value": d["spread_bps"].quantile(0.01)},
    {"item": "p99 rate spread (bps)", "value": d["spread_bps"].quantile(0.99)},
])
for m in ["inland", "coastal"]:
    for g, x in d.groupby("grp_" + m):
        sample.loc[len(sample)] = {"item": f"{m} {g}: loans / mean spread (bps)",
                                   "value": f"{len(x)} / {x['spread_bps'].mean():.2f}"}
sample.to_csv(TABLES / "ext_pricing_sample.csv", index=False)
print(sample.to_string(index=False))

# 3. Regressions.
rows = []
for m in ["inland", "coastal", "combined"]:
    groups = (["None"] if m == "coastal" else []) + QLAB
    ref = REFERENCE[m]
    terms = {f"{g} vs {ref}": [(g, 1)] for g in groups if g != ref}
    if m == "coastal":
        terms["Q5 vs Q1"] = [("Q5", 1), ("Q1", -1)]
    for spec in ["P1", "P2"]:
        D = pd.concat([pd.Series(1.0, index=d.index, name="const"), flood_block(d, m, "quintile")], axis=1)
        fe = []
        if spec == "P2":
            D = pd.concat([D, control_block(d, 4, "a")], axis=1)  # denial spec 4 controls, treatment (a)
            fe = ["county_fips", "lei"]
        r = ols(d, "spread_bps", D, fe, "census_tract", terms)
        r.insert(0, "spec", spec)
        r.insert(0, "measure", m)
        rows.append(r)
        h = r[r.term == ("Q5 vs None" if m == "coastal" else "Q5 vs Q1")].iloc[0]
        print(f"{m:8s} {spec}: {h.term} = {h.estimate:+.2f} bps [{h.ci_low:+.2f}, {h.ci_high:+.2f}] "
              f"N={h.N:,} clusters={h.n_clusters:,}", flush=True)

res = pd.concat(rows, ignore_index=True)
res["units"] = "basis points of rate spread"
res["clustering"] = "census tract (CR1)"
res.to_csv(TABLES / "ext_pricing_models.csv", index=False)
print(f"wrote ext_pricing_models.csv ({len(res)} rows)")
