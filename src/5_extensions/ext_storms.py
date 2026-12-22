"""Extension E3: did denials rise after the 2023 California winter storms?

HMDA gives only the application year, so we compare years:
  before = 2022, after = 2023 and 2024
  treated counties = FEMA Individuals and Households assistance under DR-4683 or
  DR-4699 (primary); any designation under either disaster (secondary)
Model : linear probability model,
        y = treated x 2023 + treated x 2024 + county fixed effects + year fixed effects
        S1 = as written; S2 = + log income (with missing flags), log loan amount, loan type
        Errors clustered by county (treatment is assigned by county).
Outcomes: denied (primary); denied for collateral (secondary). Results in denials per
          100 applications (percentage points).
Plan  : output/notes/extensions_prespec.md (section E3)

Outputs: output/tables/ext_storms_models.csv
         output/tables/ext_storms_rates.csv   (raw rates by group and year)
         output/tables/ext_storms_counties.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from denial_models import dummies
from ext_common import EXT, ROOT, ols, prep_hmda
from ext_download import filter_hmda
from week2_common import TABLES

# 1. Applications, 2022-2024 (all three years use the same sample rules).
raw24, _ = filter_hmda(ROOT / "data/raw/hmda/hmda_ca_2024_all.csv", "CA 2024")
parts = [raw24] + [pd.read_parquet(EXT / f"hmda_ca_{y}_sample.parquet") for y in (2022, 2023)]
d = pd.concat([prep_hmda(p, "06") for p in parts], ignore_index=True)
n_all = len(d)
d = d[d["county_code"].notna() & d["county_code"].str.startswith("06")].reset_index(drop=True)
print(f"applications 2022-2024: {n_all:,}; with a California county: {len(d):,}")

# 2. Treated counties from the FEMA declarations file.
decl = pd.read_csv(EXT / "fema_declarations_CA_DR4683_DR4699.csv", dtype=str)
decl["county_code"] = "06" + decl["fipsCountyCode"]
ih = set(decl.loc[decl["ihProgramDeclared"] == "True", "county_code"])
anyd = set(decl["county_code"])
d["treated_ih"] = d["county_code"].isin(ih).astype(float)
d["treated_any"] = d["county_code"].isin(anyd).astype(float)
pd.DataFrame({"county_code": sorted(d["county_code"].unique())}).assign(
    individual_assistance=lambda x: x["county_code"].isin(ih),
    any_designation=lambda x: x["county_code"].isin(anyd)).to_csv(TABLES / "ext_storms_counties.csv", index=False)
print(f"counties: {d['county_code'].nunique()}; treated (IH): {len(ih)}; treated (any): {len(anyd)}")

# 3. Outcomes and controls.
d["collateral"] = ((d["denied"] == 1) & (d["reason_collateral"] == 1)).astype(float)
d["denied"] = d["denied"].astype(float)
for y in (2023, 2024):
    d[f"year{y}"] = (d["year"] == y).astype(float)
inc = d["income_usd"]
d["inc_missing"] = inc.isna().astype(float)
d["inc_nonpos"] = (inc <= 0).astype(float)
log_inc = np.log(inc.where(inc > 0))
d["log_inc"] = log_inc.fillna(log_inc.median())
assert (d["loan_amount"] > 0).all()
d["log_loan"] = np.log(d["loan_amount"])

# 4. Raw rates by treated group and year (descriptive table).
rates = pd.concat([
    d.groupby([treat, "year"])
     .agg(n_applications=("denied", "size"), n_denied=("denied", "sum"), denial_rate=("denied", "mean"),
          n_collateral=("collateral", "sum"), collateral_rate=("collateral", "mean"))
     .reset_index().rename(columns={treat: "treated"}).assign(treatment=treat)
    for treat in ["treated_ih", "treated_any"]], ignore_index=True)
rates.to_csv(TABLES / "ext_storms_rates.csv", index=False)
print(rates.to_string(index=False))

# 5. Regressions.
rows = []
for treat in ["treated_ih", "treated_any"]:
    d["t2023"] = d[treat] * d["year2023"]
    d["t2024"] = d[treat] * d["year2024"]
    for outcome in ["denied", "collateral"]:
        for spec in ["S1", "S2"]:
            D = d[["t2023", "t2024", "year2023", "year2024"]].assign(const=1.0)
            if spec == "S2":
                D = pd.concat([D, d[["log_inc", "inc_missing", "inc_nonpos", "log_loan"]],
                               dummies(d["loan_type"], "1", "loan_type")], axis=1)
            r = ols(d, outcome, D, ["county_code"], "county_code",
                    {"treated x 2023": [("t2023", 1)], "treated x 2024": [("t2024", 1)]})
            for c in ["estimate", "se", "ci_low", "ci_high"]:
                r[c] *= 100  # -> per 100 applications (percentage points)
            r.insert(0, "spec", spec)
            r.insert(0, "outcome", outcome)
            r.insert(0, "treatment", "individual assistance" if treat == "treated_ih" else "any designation")
            r["n_events"] = int(d[outcome].sum())
            rows.append(r)
            for _, x in r.iterrows():
                print(f"{treat:11s} {outcome:10s} {spec} {x.term}: {x.estimate:+.2f} pp "
                      f"[{x.ci_low:+.2f}, {x.ci_high:+.2f}] p={x.p_value:.3f} N={x.N:,} counties={x.n_clusters}",
                      flush=True)

res = pd.concat(rows, ignore_index=True)
res["units"] = "percentage points (per 100 applications)"
res["clustering"] = "county (CR1)"
res.to_csv(TABLES / "ext_storms_models.csv", index=False)
print(f"wrote ext_storms_models.csv ({len(res)} rows)")
