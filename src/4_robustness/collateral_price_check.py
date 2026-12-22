"""POST-HOC check (requested 2026-12-17 after seeing the pre-specified results):
does the coastal collateral effect survive house price and loan-to-value controls?

Not part of output/notes/reason_prespec.md. Outcome: collateral (HMDA code 4) only.
Same estimator, samples, clustering and separation handling as src/3_models/reason_models.py.

Ladder (P = + log property value with a missing indicator, + CLTV bins incl. a "missing" bin,
exactly the Week 2 spec-3 definitions; CLTV reference bin "60-80"):
  1   flood group only                       (pre-specified spec 1, reproduced)
  2   + log applicant income, log loan amount (pre-specified spec 2, reproduced)
  2P  spec 2 + P
  3   + log tract income, county FE, lender FE (pre-specified spec 3, reproduced)
  3P  spec 3 + P

Outputs: output/tables/collateral_price_check.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.stats import norm

from denial_models import cluster_vcov, dummies, fe_matrix, fit_logit, fit_lpm, flood_block, logit_ames
from reason_models import controls, drop_no_variation, frame
from week2_common import MEASURE_COL, REFERENCE, SEED, TABLES

np.random.seed(SEED)
Z95 = norm.ppf(0.975)
LADDER = {"1": (1, False), "2": (2, False), "2P": (2, True), "3": (3, False), "3P": (3, True)}
LABEL = {"1": "1: flood group only", "2": "2: + applicant income, loan amount",
         "2P": "2P: spec 2 + house price, loan-to-value", "3": "3: + tract income, county FE, lender FE",
         "3P": "3P: spec 3 + house price, loan-to-value"}


def price_block(d: pd.DataFrame) -> pd.DataFrame:
    P = pd.DataFrame({"log_pv": d["log_pv"].fillna(d["log_pv"].median()), "pv_missing": d["pv_missing"]},
                     index=d.index)
    return pd.concat([P, dummies(d["cltv_bin"], "60-80", "cltv")], axis=1)


def run(d, framing, m, key):
    spec, price = LADDER[key]
    y_col = f"{framing}_collateral"
    base = (d if framing == "rate" else d[d["has_reason"]]).reset_index(drop=True)
    rows = []
    for est in ["logit", "LPM"]:
        keep = pd.Series(True, index=base.index)
        if est == "logit":
            if spec >= 3:
                keep, _ = drop_no_variation(base, y_col, ["county_fips", "lei"])
            # separation on any binary control (missing indicators, CLTV bins): drop rows it perfectly predicts
            ctrl = controls(base, spec)
            if price:
                ctrl = pd.concat([ctrl, price_block(base)], axis=1)
            binc = [c for c in ctrl.columns if set(np.unique(ctrl[c])) <= {0.0, 1.0}]
            changed = True
            while changed:
                changed = False
                for c in binc:
                    on = keep & (ctrl[c] == 1)
                    if on.any() and base.loc[on, y_col].nunique() == 1:
                        keep &= ~on; changed = True
                if changed and spec >= 3:
                    k2, _ = drop_no_variation(base[keep], y_col, ["county_fips", "lei"])
                    keep.loc[k2.index] &= k2
        sub = base[keep].reset_index(drop=True)
        F = flood_block(sub, m, "quintile")
        C = controls(sub, spec)
        if price:
            C = pd.concat([C, price_block(sub)], axis=1)
        D = pd.concat([pd.Series(1.0, index=sub.index, name="const"), F, C], axis=1)
        D = D.loc[:, (D.std() > 0) | (D.columns == "const")]
        blocks, names = [sp.csr_matrix(D.to_numpy())], list(D.columns)
        if spec >= 3:
            seen = {}
            for f in ["county_fips", "lei"]:
                Mc = fe_matrix(sub[f])[0].tocsc()
                nm = fe_matrix(sub[f])[1]
                kc = []
                for j in range(Mc.shape[1]):
                    sig = hash(Mc.indices[Mc.indptr[j]:Mc.indptr[j + 1]].tobytes())
                    if sig not in seen:
                        seen[sig] = nm[j]; kc.append(j)
                blocks.append(Mc[:, kc].tocsr()); names += [nm[j] for j in kc]
        X = sp.hstack(blocks, format="csr")
        y = sub[y_col].to_numpy(float)
        cl = sub["census_tract"].to_numpy()
        fcols = list(range(1, 1 + F.shape[1]))
        grp = sub["grp_" + m]
        common = dict(framing=framing, measure=m, spec=key, spec_label=LABEL[key], estimator=est,
                      post_hoc=key.endswith("P"), N=len(y), n_events=int(y.sum()), n_denials=int(sub["denied"].sum()),
                      n_clusters=sub["census_tract"].nunique(), n_lenders=sub["lei"].nunique(),
                      n_rows_dropped=len(base) - len(sub), top_group_N=int((grp == "Q5").sum()),
                      top_group_denials=int(sub.loc[grp == "Q5", "denied"].sum()),
                      top_group_events=int(y[(grp == "Q5").to_numpy()].sum()),
                      clustering="census tract (CR1)")
        if est == "logit":
            b, Hinv, r, it, conv = fit_logit(X, y)
            V, _ = cluster_vcov(X, r, Hinv, cl)
            for a in logit_ames(X, b, V, fcols, "quintile", m == "coastal"):
                term = a["term"] if isinstance(a["term"], str) else f"{names[a['term']]} vs {REFERENCE[m]}"
                rows.append(dict(common, term=term, estimate_pp=100 * a["ame"], se_pp=100 * a["se"],
                                 ci_low_pp=100 * (a["ame"] - Z95 * a["se"]), ci_high_pp=100 * (a["ame"] + Z95 * a["se"]),
                                 p_value=2 * norm.sf(abs(a["ame"] / a["se"])), converged=conv))
        else:
            bl, Hl, rl = fit_lpm(X, y)
            Vl, _ = cluster_vcov(X, rl, Hl, cl)
            terms = [(f"{names[j]} vs {REFERENCE[m]}", bl[j], np.sqrt(Vl[j, j])) for j in fcols]
            if m == "coastal":
                i1, i5 = fcols[F.columns.get_loc("Q1")], fcols[F.columns.get_loc("Q5")]
                terms.append(("Q5 vs Q1", bl[i5] - bl[i1], np.sqrt(Vl[i5, i5] + Vl[i1, i1] - 2 * Vl[i5, i1])))
            for term, e, se in terms:
                rows.append(dict(common, term=term, estimate_pp=100 * e, se_pp=100 * se,
                                 ci_low_pp=100 * (e - Z95 * se), ci_high_pp=100 * (e + Z95 * se),
                                 p_value=2 * norm.sf(abs(e / se)), converged=True))
    return rows


def main():
    d = frame()
    # how different are coastal-risk applicants on price / LTV? (context for the note)
    g = d.groupby("grp_coastal")
    ctx = pd.DataFrame({"N": g.size(), "median_property_value": g["property_value"].median(),
                        "median_cltv": g["cltv"].median(), "median_income_usd": g["income_usd"].median(),
                        "pv_missing_share": g["pv_missing"].mean()})
    print("coastal groups, applicant context:\n" + ctx.round(3).to_string())
    ctx.to_csv(TABLES / "collateral_price_check_context.csv")
    rows = []
    for framing in ["rate", "share"]:
        for m in MEASURE_COL:
            for key in LADDER:
                rr = run(d, framing, m, key)
                rows += rr
                h = [r for r in rr if r["estimator"] == "logit" and r["term"] == ("Q5 vs None" if m == "coastal" else "Q5 vs Q1")][0]
                print(f"{framing:5s} {m:8s} {key:2s} N={h['N']:>7,} events={h['n_events']:>5,} top: {h['top_group_events']}/"
                      f"{h['top_group_denials']} {h['term']}: {h['estimate_pp']:+.3f} [{h['ci_low_pp']:+.3f}, "
                      f"{h['ci_high_pp']:+.3f}] conv={h['converged']}", flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(TABLES / "collateral_price_check.csv", index=False)
    print(f"rows {len(res)}; all logits converged: {bool(res[res.estimator == 'logit'].converged.all())}")


if __name__ == "__main__":
    main()
