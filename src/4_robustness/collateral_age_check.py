"""POST-HOC check #2 (requested 2026-12-18, after seeing the pre-specified results and the price/LTV check):
does the coastal collateral effect survive controls for the age of the tract's housing stock?

Not part of output/notes/reason_prespec.md. Outcome: collateral (HMDA code 4) only.
Same estimator, samples, clustering and separation handling as src/4_robustness/collateral_price_check.py.

Housing-age block H (fixed before running; tract level, ACS 2019-2023 5-year B25034 "year structure built"):
  share_pre1960  = (built 1950-59 + 1940-49 + 1939 or earlier) / total units
  share_1960_79  = (built 1960-69 + 1970-79) / total units
  (reference: built 1980 or later)
  age_missing    = 1 if the tract has no B25034 total (shares filled with the sample median)
B25035 (median year built) is used for the context table only (it is top-coded at 1939).

Ladder:
  1    flood group only                                   (pre-specified spec 1, reproduced)
  2    + log applicant income, log loan amount            (pre-specified spec 2, reproduced)
  2H   spec 2 + H
  3    + log tract income, county FE, lender FE           (pre-specified spec 3, reproduced)
  3H   spec 3 + H
  3PH  spec 3 + house price / loan-to-value block P + H   (P as in collateral_price_check.py)

Outputs: output/tables/collateral_age_check.csv, output/tables/collateral_age_check_context.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.stats import norm

from collateral_price_check import price_block
from denial_models import cluster_vcov, fe_matrix, fit_logit, fit_lpm, flood_block, logit_ames
from reason_models import controls, drop_no_variation, frame
from week2_common import MEASURE_COL, REFERENCE, SEED, TABLES, ROOT

np.random.seed(SEED)
Z95 = norm.ppf(0.975)
ACS = ROOT / "data" / "raw" / "acs"
LADDER = {"1": (1, False, False), "2": (2, False, False), "2H": (2, False, True),
          "3": (3, False, False), "3H": (3, False, True), "3PH": (3, True, True)}
LABEL = {"1": "1: flood group only", "2": "2: + applicant income, loan amount",
         "2H": "2H: spec 2 + housing age", "3": "3: + tract income, county FE, lender FE",
         "3H": "3H: spec 3 + housing age", "3PH": "3PH: spec 3 + house price, loan-to-value, housing age"}


def read_sf(table: str) -> pd.DataFrame:
    x = pd.read_csv(ACS / f"acsdt5y2023-{table}.dat", sep="|", dtype=str)
    x = x[x["GEO_ID"].str.startswith("1400000US06")].copy()
    x["tract"] = x["GEO_ID"].str[-11:]
    est = [c for c in x.columns if "_E" in c]
    for c in est:
        v = pd.to_numeric(x[c], errors="coerce")
        x[c] = v.where(v >= 0)  # negative values are ACS sentinels
    return x.set_index("tract")[est]


def housing_age() -> pd.DataFrame:
    b = read_sf("b25034")
    e = lambda k: b[f"B25034_E{k:03d}"]
    tot = e(1).where(e(1) > 0)
    out = pd.DataFrame({"share_pre1960": (e(9) + e(10) + e(11)) / tot,
                        "share_1960_79": (e(7) + e(8)) / tot})
    out["median_year_built"] = read_sf("b25035")["B25035_E001"]
    return out


def age_block(d: pd.DataFrame) -> pd.DataFrame:
    miss = d["share_pre1960"].isna() | d["share_1960_79"].isna()
    return pd.DataFrame({"share_pre1960": d["share_pre1960"].fillna(d["share_pre1960"].median()),
                         "share_1960_79": d["share_1960_79"].fillna(d["share_1960_79"].median()),
                         "age_missing": miss.astype(float)}, index=d.index)


def extra(d, price, age):
    C = []
    if price:
        C.append(price_block(d))
    if age:
        C.append(age_block(d))
    return C


def run(d, framing, m, key):
    spec, price, age = LADDER[key]
    y_col = f"{framing}_collateral"
    base = (d if framing == "rate" else d[d["has_reason"]]).reset_index(drop=True)
    rows = []
    for est in ["logit", "LPM"]:
        keep = pd.Series(True, index=base.index)
        if est == "logit":
            if spec >= 3:
                keep, _ = drop_no_variation(base, y_col, ["county_fips", "lei"])
            ctrl = pd.concat([controls(base, spec)] + extra(base, price, age), axis=1)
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
        C = pd.concat([controls(sub, spec)] + extra(sub, price, age), axis=1)
        D = pd.concat([pd.Series(1.0, index=sub.index, name="const"), F, C], axis=1)
        D = D.loc[:, (D.std() > 0) | (D.columns == "const")]
        blocks, names = [sp.csr_matrix(D.to_numpy())], list(D.columns)
        if spec >= 3:
            seen = {}
            for f in ["county_fips", "lei"]:
                Mc, nm = fe_matrix(sub[f])
                Mc = Mc.tocsc()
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
                      post_hoc=key not in ("1", "2", "3"), N=len(y), n_events=int(y.sum()),
                      n_denials=int(sub["denied"].sum()), n_clusters=sub["census_tract"].nunique(),
                      n_lenders=sub["lei"].nunique(), n_rows_dropped=len(base) - len(sub),
                      top_group_N=int((grp == "Q5").sum()),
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
            # housing-age coefficients themselves (log-odds scale is not reported; sign only, for the note)
            for c in ["share_pre1960", "share_1960_79"]:
                if c in names:
                    j = names.index(c)
                    rows.append(dict(common, term=f"coef:{c}", estimate_pp=np.nan, se_pp=np.nan,
                                     ci_low_pp=np.nan, ci_high_pp=np.nan,
                                     p_value=2 * norm.sf(abs(b[j] / np.sqrt(V[j, j]))), converged=conv,
                                     coef_sign=float(np.sign(b[j]))))
        else:
            bl, Hl, rl = fit_lpm(X, y)
            Vl, _ = cluster_vcov(X, rl, Hl, cl)
            terms = [(f"{names[j]} vs {REFERENCE[m]}", bl[j], np.sqrt(Vl[j, j])) for j in fcols]
            if m == "coastal":
                i1, i5 = fcols[F.columns.get_loc("Q1")], fcols[F.columns.get_loc("Q5")]
                terms.append(("Q5 vs Q1", bl[i5] - bl[i1], np.sqrt(Vl[i5, i5] + Vl[i1, i1] - 2 * Vl[i5, i1])))
            # LPM: +10 pp in a tract's pre-1960 share -> change in collateral denials per 100 apps
            for c in ["share_pre1960", "share_1960_79"]:
                if c in names:
                    j = names.index(c)
                    terms.append((f"{c} (+10 pp share)", 0.1 * bl[j], 0.1 * np.sqrt(Vl[j, j])))
            for term, e, se in terms:
                rows.append(dict(common, term=term, estimate_pp=100 * e, se_pp=100 * se,
                                 ci_low_pp=100 * (e - Z95 * se), ci_high_pp=100 * (e + Z95 * se),
                                 p_value=2 * norm.sf(abs(e / se)), converged=True))
    return rows


def main():
    d = frame()
    ha = housing_age()
    n0 = len(d)
    d = d.merge(ha, left_on="census_tract", right_index=True, how="left", validate="m:1")
    assert len(d) == n0
    print(f"housing age matched: {d['share_pre1960'].notna().mean():.4%} of applications; "
          f"tracts missing: {d.loc[d['share_pre1960'].isna(), 'census_tract'].nunique()}")
    g = d.groupby("grp_coastal")
    ctx = pd.DataFrame({"N": g.size(), "median_tract_median_year_built": g["median_year_built"].median(),
                        "mean_share_pre1960": g["share_pre1960"].mean(),
                        "mean_share_1960_79": g["share_1960_79"].mean(),
                        "mean_share_1980_plus": 1 - g["share_pre1960"].mean() - g["share_1960_79"].mean(),
                        "age_missing_share": g["share_pre1960"].apply(lambda s: s.isna().mean())})
    print("coastal groups, housing-age context:\n" + ctx.round(3).to_string())
    ctx.to_csv(TABLES / "collateral_age_check_context.csv")
    rows = []
    for framing in ["rate", "share"]:
        for m in MEASURE_COL:
            for key in LADDER:
                rr = run(d, framing, m, key)
                rows += rr
                h = [r for r in rr if r["estimator"] == "logit" and r["term"] == ("Q5 vs None" if m == "coastal" else "Q5 vs Q1")][0]
                print(f"{framing:5s} {m:8s} {key:3s} N={h['N']:>7,} events={h['n_events']:>5,} top: {h['top_group_events']}/"
                      f"{h['top_group_denials']} {h['term']}: {h['estimate_pp']:+.3f} [{h['ci_low_pp']:+.3f}, "
                      f"{h['ci_high_pp']:+.3f}] conv={h['converged']}", flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(TABLES / "collateral_age_check.csv", index=False)
    print(f"rows {len(res)}; all logits converged: {bool(res[res.estimator == 'logit'].converged.all())}")


if __name__ == "__main__":
    main()
