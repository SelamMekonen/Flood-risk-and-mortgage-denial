"""Extension E2: the headline models for Florida 2024.

Same sample rules, same controls and same estimators as California. Flood-risk groups
are recomputed within Florida (Florida's own quintiles).
  Denial : logit + linear probability model, denial spec 6 (all controls,
           county and lender fixed effects), missing-data treatment (a)
  Reasons: denied for each reason (rate framing), reason spec 3
Errors clustered by census tract. Plan: output/notes/extensions_prespec.md (section E2).

Outputs: output/tables/ext_florida_models.csv
         output/tables/ext_florida_groups.csv   (tracts, applications, denials per group)
         output/tables/ext_florida_match.csv
"""
from __future__ import annotations

import pandas as pd

from denial_models import run_one
from ext_common import EXT, build_state_frame
from reason_models import REASONS, run
from week2_common import TABLES

raw = pd.read_parquet(EXT / "hmda_fl_2024_sample.parquet")
nri = pd.read_csv(EXT / "nri_census_tracts_FL_v1.20.csv", dtype={"TRACTFIPS": str}, low_memory=False)
d, tracts, match = build_state_frame(raw, nri, "12")
match.to_csv(TABLES / "ext_florida_match.csv", index=False)
print(match.to_string(index=False))
rate = match.set_index("metric").loc["match rate", "value"]
if rate < 0.95:
    raise SystemExit(f"STOP: Florida match rate {rate:.4f} is below 0.95")

# Group sizes: tracts, applications and denials in every flood group.
rows = []
for m in ["inland", "coastal", "combined"]:
    for g, x in d.groupby("grp_" + m):
        t = tracts[tracts["grp_" + m] == g]
        col = {"inland": "IFLD_ALRB", "coastal": "CFLD_ALRB0", "combined": "FLD_ALRB_COMBINED"}[m]
        rows.append(dict(measure=m, group=g, n_tracts=len(t), rate_min=t[col].min(), rate_max=t[col].max(),
                         rate_median=t[col].median(), n_applications=len(x), n_denied=int(x["denied"].sum()),
                         denial_rate=x["denied"].mean(), n_collateral=int(x["rate_collateral"].sum())))
groups = pd.DataFrame(rows)
groups.to_csv(TABLES / "ext_florida_groups.csv", index=False)
print(groups.to_string(index=False))

# Models.
out = []
for m in ["inland", "coastal", "combined"]:
    for r in run_one(d, m, "quintile", 6, "a"):          # denial, spec 6
        out.append(dict(r, outcome="denied", model_spec="denial spec 6 (a)"))
    for reason in REASONS:                                 # reasons, spec 3
        rr, _ = run(d, reason, "rate", m, 3)
        out += [dict(r, outcome=f"denied for {reason}", model_spec="reason spec 3") for r in rr]
    head = "Q5 vs None" if m == "coastal" else "Q5 vs Q1"
    for r in out:
        if r["measure"] == m and r["estimator"] == "logit" and r["term"] == head:
            print(f"{m:8s} {r['outcome']:30s} {head}: {r['estimate_pp']:+.2f} pp "
                  f"[{r['ci_low_pp']:+.2f}, {r['ci_high_pp']:+.2f}] p={r['p_value']:.3f} "
                  f"N={r['N']:,} converged={r['converged']}", flush=True)

res = pd.DataFrame(out)
keep = ["outcome", "model_spec", "measure", "estimator", "term", "estimate_pp", "se_pp", "ci_low_pp",
        "ci_high_pp", "p_value", "N", "n_denied", "n_denials", "n_events", "n_clusters", "converged"]
res = res[[c for c in keep if c in res.columns]]
res.to_csv(TABLES / "ext_florida_models.csv", index=False)
print(f"wrote ext_florida_models.csv ({len(res)} rows); all converged: {bool(res['converged'].all())}")
