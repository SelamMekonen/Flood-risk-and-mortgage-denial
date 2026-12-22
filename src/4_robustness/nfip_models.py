"""Week 2 Step 4b: re-run the primary denial specification with NFIP measures.

Pre-specified in output/notes/nfip_prespec.md (written before any results).
Primary specification = spec 6, missing-data treatment (a), of src/3_models/denial_models.py (imported,
not modified): applicant controls, CLTV bins / log property value, tract controls, county FE,
lender FE. Outcome `denied`. Logit AMEs (pp) and LPM on the same sample; SEs clustered by tract (CR1).

Models:
  N1  paid_per_hu groups replacing NRI        (groups = primary; continuous)
  N2  claims_per_hu groups replacing NRI      (groups; continuous)
  N3  paid_per_hu groups + take-up groups
  T-<m>  NRI groups for m in inland/coastal/combined + take-up groups
  N1-spec1  paid_per_hu groups alone (context)
Groups: "None" (zero; reference) + Q1..Q5 over positive tracts; tracts with no housing-unit count
get a separate "missing" indicator (kept, not dropped).

Caveat: claims exist only where policies exist, so claims per housing unit reflects insurance
penetration as well as hazard. It is a check on the NRI measure, not a better version of it.

Output: output/tables/nfip_robustness_models.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.stats import norm

from denial_models import (CLUSTER_LABEL, build_frame, cluster_vcov, control_block, drop_no_variation,
                           fe_matrix, fit_logit, fit_lpm, flood_block, logit_ames)
from week2_common import QLAB, REFERENCE, SEED, TABLES

np.random.seed(SEED)
Z95 = norm.ppf(0.975)
CAVEAT = ("claims exist only where policies exist; claims per housing unit reflects insurance "
          "penetration as well as hazard (a check on NRI, not a better measure)")


def nfip_groups(d: pd.DataFrame, v: str, prefix: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(Q1..Q5 dummies vs None, missing-indicator frame)."""
    g = d["grp_" + v]
    Q = pd.DataFrame({f"{prefix}{q}": (g == q).astype(float) for q in QLAB}, index=d.index)
    M = pd.DataFrame({f"{prefix}missing": (g == "missing").astype(float)}, index=d.index)
    return Q, M.loc[:, M.sum() > 0]


MODELS = {
    "N1": dict(main="paid_per_hu", takeup=False, nri=None, spec=6),
    "N2": dict(main="claims_per_hu", takeup=False, nri=None, spec=6),
    "N3": dict(main="paid_per_hu", takeup=True, nri=None, spec=6),
    "T-inland": dict(main=None, takeup=True, nri="inland", spec=6),
    "T-coastal": dict(main=None, takeup=True, nri="coastal", spec=6),
    "T-combined": dict(main=None, takeup=True, nri="combined", spec=6),
    "N1-spec1": dict(main="paid_per_hu", takeup=False, nri=None, spec=1),
}


def run(d: pd.DataFrame, mid: str, form: str) -> list[dict]:
    cfg = MODELS[mid]
    spec = cfg["spec"]
    fe = ["county_fips", "lei"] if spec >= 5 else []
    # interest block(s): list of (label, columns DataFrame, reference)
    blocks_int, extra = [], []
    if cfg["main"]:
        if form == "continuous":
            z = d["z_" + cfg["main"]]
            blocks_int.append((cfg["main"], pd.DataFrame({"z_" + cfg["main"]: z.fillna(0.0)}), "continuous"))
            M = pd.DataFrame({cfg["main"] + ":missing": z.isna().astype(float)}, index=d.index)
            extra.append(M.loc[:, M.sum() > 0])  # same missing-HU indicator as the groups form
        else:
            Q, M = nfip_groups(d, cfg["main"], cfg["main"] + ":")
            blocks_int.append((cfg["main"], Q, "None")); extra.append(M)
    if cfg["nri"]:
        blocks_int.append(("NRI " + cfg["nri"], flood_block(d, cfg["nri"], "quintile"), REFERENCE[cfg["nri"]]))
    if cfg["takeup"]:
        Q, M = nfip_groups(d, "policies_per_hu", "takeup:")
        blocks_int.append(("policies_per_hu (take-up)", Q, "None")); extra.append(M)
    C = control_block(d, spec, "a")
    Xall = pd.concat([b for _, b, _ in blocks_int] + extra + [C], axis=1)
    Xall = Xall.loc[:, ~Xall.T.duplicated()]  # e.g. identical missing-HU indicators of two NFIP measures
    # logit separation: FE groups with no variation, then any binary column that perfectly predicts
    keep, dropped = drop_no_variation(d, fe)
    binc = [c for c in Xall.columns if set(np.unique(Xall[c])) <= {0.0, 1.0}]
    changed = True
    while changed:
        changed = False
        for c in binc:
            on = keep & (Xall[c] == 1)
            if on.any() and d.loc[on, "denied"].nunique() == 1:
                keep &= ~on; changed = True
        if changed and fe:
            k2, dr2 = drop_no_variation(d[keep], fe)
            keep.loc[k2.index] &= k2
            for f in fe:
                dropped[f] += dr2[f]
    sub = d[keep].reset_index(drop=True)
    Xs = Xall[keep.values].reset_index(drop=True)
    D = pd.concat([pd.Series(1.0, index=sub.index, name="const"), Xs], axis=1)
    D = D.loc[:, (D.std() > 0) | (D.columns == "const")]
    names = list(D.columns)
    mats = [sp.csr_matrix(D.to_numpy())]
    seen = {}
    for f in fe:
        Mc, nm = fe_matrix(sub[f])
        Mc = Mc.tocsc()
        kc = []
        for j in range(Mc.shape[1]):  # drop exact duplicate FE columns (collinear)
            sig = hash(Mc.indices[Mc.indptr[j]:Mc.indptr[j + 1]].tobytes())
            if sig not in seen:
                seen[sig] = nm[j]; kc.append(j)
        mats.append(Mc[:, kc].tocsr()); names += [nm[j] for j in kc]
    X = sp.hstack(mats, format="csr")
    y = sub["denied"].to_numpy(float)
    cl = sub["census_tract"].to_numpy()
    common = dict(model=mid, form=form, spec=spec, missing_treatment="(a)", N=len(y), n_denied=int(y.sum()),
                  n_clusters=sub["census_tract"].nunique(), n_lenders=sub["lei"].nunique(),
                  n_rows_dropped=len(d) - len(sub), n_lenders_dropped=dropped.get("lei", 0),
                  n_counties_dropped=dropped.get("county_fips", 0), clustering=CLUSTER_LABEL, caveat=CAVEAT)
    rows = []
    b, Hinv, r, it, conv = fit_logit(X, y)
    V, G = cluster_vcov(X, r, Hinv, cl)
    bl, Hl, rl = fit_lpm(X, y)
    Vl, _ = cluster_vcov(X, rl, Hl, cl)
    for label, B, ref in blocks_int:
        fcols = [names.index(c) for c in B.columns if c in names]
        gname = {c: c.split(":")[-1] for c in B.columns}
        cnt = {}
        if ref != "continuous":
            gcol = B.columns
            for c in gcol:
                on = Xs[c] == 1 if c in Xs else pd.Series(False, index=Xs.index)
                cnt[gname[c]] = (int(on.sum()), int(sub.loc[on.values, "denied"].sum()))
            base = (Xs[gcol].sum(axis=1) == 0)
            cnt[ref] = (int(base.sum()), int(sub.loc[base.values, "denied"].sum()))
        form_l = "continuous" if ref == "continuous" else "quintile"
        for a in logit_ames(X, b, V, fcols, form_l, ref == "None"):
            if isinstance(a["term"], str):
                term = a["term"]
            else:
                term = f"{gname[names[a['term']]]} vs {ref}"
            g1 = term.split(" vs ")[0]
            rows.append(dict(common, estimator="logit", block=label, term=term,
                             group_N=cnt.get(g1, (np.nan,))[0], group_denied=cnt.get(g1, (np.nan, np.nan))[1],
                             estimate_pp=100 * a["ame"], se_pp=100 * a["se"],
                             ci_low_pp=100 * (a["ame"] - Z95 * a["se"]), ci_high_pp=100 * (a["ame"] + Z95 * a["se"]),
                             p_value=2 * norm.sf(abs(a["ame"] / a["se"])), converged=conv, iterations=it))
        terms = [(f"{gname[names[j]]} vs {ref}" if ref != "continuous" else "per +1 SD of log(1+x)",
                  bl[j], np.sqrt(Vl[j, j])) for j in fcols]
        if ref == "None":
            i1, i5 = fcols[0], fcols[-1]
            terms.append(("Q5 vs Q1", bl[i5] - bl[i1], np.sqrt(Vl[i5, i5] + Vl[i1, i1] - 2 * Vl[i5, i1])))
        for term, e, se in terms:
            g1 = term.split(" vs ")[0]
            rows.append(dict(common, estimator="LPM", block=label, term=term,
                             group_N=cnt.get(g1, (np.nan,))[0], group_denied=cnt.get(g1, (np.nan, np.nan))[1],
                             estimate_pp=100 * e, se_pp=100 * se, ci_low_pp=100 * (e - Z95 * se),
                             ci_high_pp=100 * (e + Z95 * se), p_value=2 * norm.sf(abs(e / se)),
                             converged=True, iterations=1))
    for r_ in rows:
        if r_["term"] == "per +1 tract-level SD":
            r_["term"] = "per +1 SD of log(1+x)"
    return rows


def main():
    d = build_frame()
    m = pd.read_csv(TABLES / "nfip_tract_measures.csv", dtype={"tract_fips": str, "county_fips": str},
                    keep_default_na=False, na_values=[""])  # keep the group label "None" as a string
    keep = ["tract_fips"] + [c for c in m.columns if c.startswith(("grp_", "z_"))]
    n0 = len(d)
    d = d.merge(m[keep], left_on="census_tract", right_on="tract_fips", how="left", validate="m:1")
    assert len(d) == n0 and d["grp_paid_per_hu"].notna().all()
    print("applications by paid_per_hu group:", d["grp_paid_per_hu"].value_counts().to_dict())
    print("applications by take-up group:", d["grp_policies_per_hu"].value_counts().to_dict())
    rows = []
    plan = [("N1", "groups"), ("N1", "continuous"), ("N2", "groups"), ("N2", "continuous"), ("N3", "groups"),
            ("T-inland", "groups"), ("T-coastal", "groups"), ("T-combined", "groups"), ("N1-spec1", "groups")]
    for mid, form in plan:
        rr = run(d, mid, form)
        rows += rr
        lg = [r for r in rr if r["estimator"] == "logit"]
        h = lg[-1] if form == "continuous" else next(r for r in lg if r["term"].startswith("Q5 vs"))
        print(f"{mid:11s} {form:10s} N={h['N']:>7,} denied={h['n_denied']:>6,} clusters={h['n_clusters']:,} "
              f"conv={h['converged']} | {h['block']} {h['term']}: {h['estimate_pp']:+.3f} "
              f"[{h['ci_low_pp']:+.3f}, {h['ci_high_pp']:+.3f}]", flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(TABLES / "nfip_robustness_models.csv", index=False)
    print(f"rows {len(res)}; all logits converged: {bool(res[res.estimator == 'logit'].converged.all())}")


if __name__ == "__main__":
    main()
