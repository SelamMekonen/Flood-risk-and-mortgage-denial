"""Week 2, Part B: specification ladder for P(denied) on tract flood risk.

Models (all on the 243,952 applications matched to an NRI tract):
  spec 1  flood risk alone
  spec 2  + log applicant income, log loan amount, loan type, DTI category
  spec 3  + CLTV bins, log property value
  spec 4  + log tract median household income, log tract population (ACS)
  spec 5  + county fixed effects
  spec 6  + lender (LEI) fixed effects
Flood risk enters as (i) quintile dummies, reference = lowest quintile for inland /
combined and "None" for coastal (Q5-vs-Q1 contrast also reported), matching the
Week 1 descriptives; (ii) the continuous EAL rate standardized over the 9,106 NRI
tracts (1 SD = one tract-level SD).

Missing data (run side by side):
  (a) missing-indicator categories, all rows (primary)
  (b) no property value / CLTV / DTI controls at all, all rows
  (c) complete cases only: one fixed sample across specs 1-6 (rows with property
      value, CLTV, DTI, income > 0 and tract income all present)
Applicant income <= 0 / missing and suppressed tract income get indicators in (a)
and (b) and are dropped in (c) (decision recorded 2026-11-13).

Estimators: logit (Newton-Raphson on a sparse design with fixed effects as
dummies) and a linear probability model with the same fixed effects. FE groups with
no outcome variation (e.g. lenders that never deny) are dropped from the logit; the
LPM is fit on the same estimation sample so the two differ only in functional form.

Standard errors: clustered by census tract, CR1 = H^-1 B H^-1 * G/(G-1) * (N-1)/(N-K)
(the statsmodels / Stata small-sample factor). Logit marginal effects are average
marginal effects (AME) in percentage points with delta-method SEs from the clustered
covariance: discrete changes Qk-vs-reference (all flood dummies set to the
reference, then to Qk, for every row) and the AME of +1 tract-level SD.
Fixed-effect dummies are included in the gradient, so the SE accounts for them.

Outputs: output/tables/denial_models.csv, output/tables/denial_models_formatted.md
"""
from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.special import expit
from scipy.stats import norm

from week2_common import MEASURE_COL, QLAB, REFERENCE, TABLES, load_applications, load_tracts

Z95 = norm.ppf(0.975)
CLUSTER_LABEL = "census tract (CR1: G/(G-1)*(N-1)/(N-K))"
SPEC_LABEL = {
    1: "1: flood risk only",
    2: "2: + log income, log loan amount, loan type, DTI",
    3: "3: + CLTV bins, log property value",
    4: "4: + log tract median HH income, log tract population",
    5: "5: + county FE",
    6: "6: + lender (LEI) FE",
}
MISS_LABEL = {"a": "(a) missing-indicator, all rows",
              "b": "(b) no PV/CLTV/DTI controls, all rows",
              "c": "(c) complete cases"}
CLTV_EDGES = [-np.inf, 60, 80, 90, 95, 100, np.inf]
CLTV_LABS = ["<=60", "60-80", "80-90", "90-95", "95-100", ">100"]


# ----------------------------------------------------------------------------- data
def build_frame() -> pd.DataFrame:
    d = load_applications().reset_index(drop=True)
    t = load_tracts()
    d["IFLD_ALRB"] = d["census_tract"].map(t.set_index("tract_fips")["IFLD_ALRB"])
    for m, col in MEASURE_COL.items():
        mu, sd = t[col].mean(), t[col].std(ddof=0)  # tract-level standardization
        d["z_" + m] = (d[col] - mu) / sd
        d["sd_" + m] = sd

    inc = d["income_usd"]
    d["inc_missing"] = inc.isna().astype(float)
    d["inc_nonpos"] = (inc <= 0).astype(float)
    ok = inc > 0
    d["log_inc"] = np.where(ok, np.log(inc.where(ok)), np.nan)
    d["log_loan"] = np.log(d["loan_amount"])
    d["pv_missing"] = d["property_value"].isna().astype(float)
    d["log_pv"] = np.log(d["property_value"])
    d["cltv_bin"] = pd.cut(d["cltv"], CLTV_EDGES, labels=CLTV_LABS, right=True).astype(str)
    d.loc[d["cltv"].isna(), "cltv_bin"] = "missing"
    d["dti"] = d["dti_cat"].astype(str).where(d["dti_cat"].notna(), "missing")
    d["loan_type"] = d["loan_type"].astype(str)
    d["tinc_missing"] = d["acs_median_hh_income"].isna().astype(float)
    d["log_tinc"] = np.log(d["acs_median_hh_income"])
    d["log_tpop"] = np.log(d["acs_total_pop"])
    d["complete"] = (d["property_value"].notna() & d["cltv"].notna() & d["dti_cat"].notna()
                     & ok & d["acs_median_hh_income"].notna())
    assert d["log_loan"].notna().all() and d["log_tpop"].notna().all()
    assert d["county_fips"].notna().all() and d["lei"].notna().all()
    return d


def dummies(s: pd.Series, ref: str, prefix: str) -> pd.DataFrame:
    D = pd.get_dummies(s, prefix=prefix, prefix_sep=":", dtype=float)
    return D.drop(columns=f"{prefix}:{ref}", errors="ignore")


def filled(x: pd.Series) -> pd.Series:
    return x.fillna(x.median())


def control_block(d: pd.DataFrame, spec: int, miss: str) -> pd.DataFrame:
    cols = {}
    if spec >= 2:
        cols["log_inc"] = filled(d["log_inc"])
        if miss in "ab":
            cols["inc_missing"], cols["inc_nonpos"] = d["inc_missing"], d["inc_nonpos"]
        cols["log_loan"] = d["log_loan"]
        out = [pd.DataFrame(cols, index=d.index), dummies(d["loan_type"], "1", "loan_type")]
        if miss != "b":
            out.append(dummies(d["dti"], "<20%", "dti"))
    else:
        return pd.DataFrame(index=d.index)
    if spec >= 3 and miss != "b":
        c3 = {"log_pv": filled(d["log_pv"])}
        if miss == "a":
            c3["pv_missing"] = d["pv_missing"]
        out += [pd.DataFrame(c3, index=d.index), dummies(d["cltv_bin"], "60-80", "cltv")]
    if spec >= 4:
        c4 = {"log_tinc": filled(d["log_tinc"]), "log_tpop": d["log_tpop"]}
        if miss in "ab":
            c4["tinc_missing"] = d["tinc_missing"]
        out.append(pd.DataFrame(c4, index=d.index))
    X = pd.concat(out, axis=1)
    return X.loc[:, X.std() > 0]  # e.g. missing-indicator columns that are all 0 in (c)


def flood_block(d: pd.DataFrame, m: str, form: str) -> pd.DataFrame:
    if form == "continuous":
        return pd.DataFrame({"z": d["z_" + m]}, index=d.index)
    levels = (["None"] if m == "coastal" else []) + QLAB
    D = pd.get_dummies(pd.Categorical(d["grp_" + m], categories=levels), dtype=float)
    D.columns = [str(c) for c in D.columns]
    return D.drop(columns=REFERENCE[m])


def drop_no_variation(d: pd.DataFrame, fe: list[str]) -> tuple[pd.Series, dict]:
    """Iteratively drop FE groups whose outcome is all 0 or all 1 (logit separation)."""
    keep = pd.Series(True, index=d.index)
    dropped = {f: 0 for f in fe}
    while fe:
        changed = False
        for f in fe:
            mu = d.loc[keep, "denied"].groupby(d.loc[keep, f]).transform("mean")
            bad = (mu == 0) | (mu == 1)
            if bad.any():
                dropped[f] += d.loc[keep][bad][f].nunique()
                keep.loc[bad[bad].index] = False
                changed = True
        if not changed:
            break
    return keep, dropped


def fe_matrix(s: pd.Series) -> tuple[sp.csr_matrix, list[str]]:
    codes, uniq = pd.factorize(s, sort=True)
    n, k = len(s), len(uniq)
    M = sp.csr_matrix((np.ones(n), (np.arange(n), codes)), shape=(n, k))
    return M[:, 1:], [f"{s.name}:{u}" for u in uniq[1:]]  # drop first level


# ----------------------------------------------------------------------------- estimation
def cluster_vcov(X: sp.csr_matrix, resid: np.ndarray, Hinv: np.ndarray, cl: np.ndarray) -> tuple[np.ndarray, int]:
    codes, uniq = pd.factorize(cl)
    G, (N, K) = len(uniq), X.shape
    C = sp.csr_matrix((np.ones(N), (codes, np.arange(N))), shape=(G, N))
    S = (C @ X.multiply(resid[:, None]).tocsr()).toarray()
    B = S.T @ S
    adj = G / (G - 1) * (N - 1) / (N - K)
    return adj * Hinv @ B @ Hinv, G


def fit_logit(X: sp.csr_matrix, y: np.ndarray, tol: float = 1e-9, maxit: int = 200):
    b = np.zeros(X.shape[1])
    b[0] = np.log(y.mean() / (1 - y.mean()))  # column 0 is the intercept
    for it in range(maxit):
        eta = X @ b
        mu = expit(eta)
        ll = np.sum(y * eta - np.logaddexp(0, eta))
        g = X.T @ (y - mu)
        H = (X.T.multiply(mu * (1 - mu)) @ X).toarray()
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        full_step = np.max(np.abs(step))
        if full_step > 5:  # trust-region cap: plain Newton overshoots small high-denial lender FEs
            step *= 5 / full_step
        s = 1.0
        while True:  # step halving guards against overshooting
            eta_n = X @ (b + s * step)
            ll_n = np.sum(y * eta_n - np.logaddexp(0, eta_n))
            if ll_n >= ll - 1e-12 or s < 1e-6:
                break
            s /= 2
        b = b + s * step
        if full_step < tol:  # converged only on a full, uncapped Newton step
            break
    eta = X @ b
    mu = expit(eta)
    H = (X.T.multiply(mu * (1 - mu)) @ X).toarray()
    grad_max = float(np.max(np.abs(X.T @ (y - mu)))) / len(y)  # mean score, scale-free in N
    return b, np.linalg.inv(H), y - mu, it + 1, bool(full_step < tol and grad_max < 1e-8)


def fit_lpm(X: sp.csr_matrix, y: np.ndarray):
    XtX = (X.T @ X).toarray()
    Hinv = np.linalg.inv(XtX)
    b = Hinv @ (X.T @ y)
    return b, Hinv, y - X @ b


def logit_ames(X: sp.csr_matrix, b: np.ndarray, V: np.ndarray, fcols: list[int], form: str,
               ref_is_none: bool) -> list[dict]:
    """AMEs (probability units) with delta-method SEs. fcols = flood column indices."""
    N = X.shape[0]
    out = []
    if form == "continuous":
        j = fcols[0]
        eta = X @ b
        mu = expit(eta)
        f = mu * (1 - mu)
        fp = f * (1 - 2 * mu)
        ame = b[j] * f.mean()
        grad = b[j] * (X.T @ fp) / N
        grad[j] += f.mean()
        out.append(("per +1 tract-level SD", ame, grad))
        return [dict(term=t, ame=a, se=float(np.sqrt(gr @ V @ gr))) for t, a, gr in out]

    base_eta = X @ b - X[:, fcols] @ b[fcols]  # linear index with all flood dummies at reference
    mask = np.ones(X.shape[1]); mask[fcols] = 0
    Xb = (X @ sp.diags(mask)).tocsr()  # design with every flood dummy set to the reference
    F0, f0 = expit(base_eta), expit(base_eta) * (1 - expit(base_eta))
    probs = {}
    for j in fcols:
        Fj = expit(base_eta + b[j])
        fj = Fj * (1 - Fj)
        grad = (Xb.T @ (fj - f0)) / N
        grad[j] += fj.mean()
        probs[j] = (Fj, fj)
        out.append((j, (Fj - F0).mean(), grad))
    res = [dict(term=j, ame=a, se=float(np.sqrt(gr @ V @ gr))) for j, a, gr in out]
    if ref_is_none:  # coastal: Q5 vs Q1 contrast = AME(Q5 vs None) - AME(Q1 vs None)
        g5 = dict(zip([o[0] for o in out], [o[2] for o in out]))
        a5 = dict(zip([o[0] for o in out], [o[1] for o in out]))
        j1, j5 = fcols[0], fcols[-1]
        gr = g5[j5] - g5[j1]
        res.append(dict(term="Q5 vs Q1", ame=a5[j5] - a5[j1], se=float(np.sqrt(gr @ V @ gr))))
    return res


# ----------------------------------------------------------------------------- validation
def validate(d: pd.DataFrame) -> None:
    """Check the hand-rolled logit/LPM + clustered SEs against statsmodels on spec 5 (a)."""
    import statsmodels.api as sm
    sub = d.sample(40000, random_state=7).reset_index(drop=True)
    F = flood_block(sub, "inland", "quintile")
    Cn = control_block(sub, 4, "a")
    Cf = dummies(sub["county_fips"], sorted(sub["county_fips"].unique())[0], "county")
    Xd = pd.concat([pd.Series(1.0, index=sub.index, name="const"), F, Cn, Cf], axis=1)
    Xd = Xd.loc[:, (Xd.std() > 0) | (Xd.columns == "const")]
    keep, _ = drop_no_variation(sub, ["county_fips"])
    Xd, s2 = Xd[keep.values], sub[keep.values]
    Xd = Xd.loc[:, (Xd.std() > 0) | (Xd.columns == "const")]
    y = s2["denied"].to_numpy(float)
    X = sp.csr_matrix(Xd.to_numpy())
    b, Hinv, r, _, conv = fit_logit(X, y)
    V, _ = cluster_vcov(X, r, Hinv, s2["census_tract"].to_numpy())
    sm_l = sm.Logit(y, Xd.to_numpy()).fit(disp=0, method="newton", maxiter=100,
                                          cov_type="cluster", cov_kwds={"groups": pd.factorize(s2["census_tract"])[0]})
    e_b = np.max(np.abs(b - sm_l.params)); e_se = np.max(np.abs(np.sqrt(np.diag(V)) / sm_l.bse - 1))
    bl, Hl, rl = fit_lpm(X, y)
    Vl, _ = cluster_vcov(X, rl, Hl, s2["census_tract"].to_numpy())
    sm_o = sm.OLS(y, Xd.to_numpy()).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(s2["census_tract"])[0]})
    e_bl = np.max(np.abs(bl - sm_o.params)); e_sel = np.max(np.abs(np.sqrt(np.diag(Vl)) / sm_o.bse - 1))
    # AME check vs finite differences of the mean predicted probability
    fcols = [list(Xd.columns).index(c) for c in F.columns]
    am = logit_ames(X, b, V, fcols, "quintile", False)
    j = fcols[-1]
    X1 = Xd.copy(); X1[F.columns] = 0.0; X1[F.columns[-1]] = 1.0
    X0 = Xd.copy(); X0[F.columns] = 0.0
    fd = expit(X1.to_numpy() @ b).mean() - expit(X0.to_numpy() @ b).mean()
    print(f"VALIDATION (n={len(y):,}, k={X.shape[1]}): logit max|db|={e_b:.2e}, max SE rel diff={e_se:.2e}, "
          f"converged={conv}; LPM max|db|={e_bl:.2e}, max SE rel diff={e_sel:.2e}; "
          f"AME Q5 {am[-1]['ame']:.6f} vs direct {fd:.6f}")
    assert e_b < 1e-6 and e_se < 1e-4 and e_bl < 1e-8 and e_sel < 1e-6 and abs(am[-1]["ame"] - fd) < 1e-9


# ----------------------------------------------------------------------------- main
def run_one(d: pd.DataFrame, m: str, form: str, spec: int, miss: str) -> list[dict]:
    sub = d[d["complete"]] if miss == "c" else d
    fe = (["county_fips"] if spec >= 5 else []) + (["lei"] if spec >= 6 else [])
    keep, dropped = drop_no_variation(sub, fe)
    sub = sub[keep].reset_index(drop=True)
    F = flood_block(sub, m, form)
    C = control_block(sub, spec, miss)
    D = pd.concat([pd.Series(1.0, index=sub.index, name="const"), F, C], axis=1)
    blocks, names = [sp.csr_matrix(D.to_numpy())], list(D.columns)
    for f in fe:
        M, nm = fe_matrix(sub[f])
        blocks.append(M); names += nm
    X = sp.hstack(blocks, format="csr")
    y = sub["denied"].to_numpy(float)
    cl = sub["census_tract"].to_numpy()
    fcols = list(range(1, 1 + F.shape[1]))
    ref_none = (form == "quintile" and m == "coastal")
    common = dict(measure=m, flood_form=form, spec=spec, spec_label=SPEC_LABEL[spec],
                  missing=miss, missing_label=MISS_LABEL[miss], N=len(y), n_denied=int(y.sum()),
                  denial_rate=y.mean(), n_params=X.shape[1], clustering=CLUSTER_LABEL,
                  n_lenders_dropped_no_variation=dropped.get("lei", 0),
                  n_counties_dropped_no_variation=dropped.get("county_fips", 0),
                  rate_sd_tract=float(sub["sd_" + m].iloc[0]))
    rows = []

    b, Hinv, r, iters, conv = fit_logit(X, y)
    V, G = cluster_vcov(X, r, Hinv, cl)
    ames = logit_ames(X, b, V, fcols, form, ref_none)
    for a in ames:
        j = a["term"]
        if isinstance(j, (int, np.integer)):
            term = f"{names[j]} vs {REFERENCE[m]}"
            coef, cse = b[j], np.sqrt(V[j, j])
        else:
            term = j
            if j == "Q5 vs Q1":
                i1, i5 = fcols[0], fcols[-1]
                coef = b[i5] - b[i1]
                cse = np.sqrt(V[i5, i5] + V[i1, i1] - 2 * V[i5, i1])
            else:
                coef, cse = b[fcols[0]], np.sqrt(V[fcols[0], fcols[0]])
        rows.append(dict(common, estimator="logit", term=term, n_clusters=G,
                         coef=coef, coef_se=cse, estimate_pp=100 * a["ame"], se_pp=100 * a["se"],
                         ci_low_pp=100 * (a["ame"] - Z95 * a["se"]), ci_high_pp=100 * (a["ame"] + Z95 * a["se"]),
                         p_value=2 * norm.sf(abs(a["ame"] / a["se"])), converged=conv, iterations=iters))

    bl, Hl, rl = fit_lpm(X, y)
    Vl, G = cluster_vcov(X, rl, Hl, cl)
    terms = [(f"{names[j]} vs {REFERENCE[m]}" if form == "quintile" else "per +1 tract-level SD",
              bl[j], np.sqrt(Vl[j, j])) for j in fcols]
    if ref_none:
        i1, i5 = fcols[0], fcols[-1]
        terms.append(("Q5 vs Q1", bl[i5] - bl[i1], np.sqrt(Vl[i5, i5] + Vl[i1, i1] - 2 * Vl[i5, i1])))
    for term, est, se in terms:
        rows.append(dict(common, estimator="LPM", term=term, n_clusters=G, coef=est, coef_se=se,
                         estimate_pp=100 * est, se_pp=100 * se,
                         ci_low_pp=100 * (est - Z95 * se), ci_high_pp=100 * (est + Z95 * se),
                         p_value=2 * norm.sf(abs(est / se)), converged=True, iterations=1))
    return rows


def fmt_cell(r: pd.Series) -> str:
    stars = "***" if r.p_value < .001 else "**" if r.p_value < .01 else "*" if r.p_value < .05 else ""
    return f"{r.estimate_pp:+.2f}{stars} [{r.ci_low_pp:+.2f}, {r.ci_high_pp:+.2f}]"


def write_markdown(res: pd.DataFrame) -> None:
    L = ["# Denial models: specification ladder", "",
         "<!-- Generated by src/3_models/denial_models.py from output/tables/denial_models.csv; do not edit by hand. -->", "",
         "Outcome: `denied` (1 = application denied). Logit cells are **average marginal effects in percentage "
         "points** with 95% CIs; LPM cells are coefficients in percentage points. "
         f"Standard errors clustered by **{CLUSTER_LABEL}**. "
         "Stars: * p<0.05, ** p<0.01, *** p<0.001.", "",
         "Headline term: top vs bottom flood-risk quintile (tract quintiles; reference Q1 for inland and combined). "
         "For coastal, the bottom group is \"None\" (no coastal risk, 8,421 tracts) and the headline is the "
         "**Q5 vs Q1 contrast among tracts with positive coastal risk**; Q5 vs None is in the CSV. "
         "Continuous rows: effect of +1 tract-level SD of the EAL rate.", "",
         "Missing data: (a) missing-indicator categories, all rows (primary); (b) property value, CLTV and DTI "
         "controls omitted, all rows, so specs 2 and 3 are identical under (b); (c) complete cases, one fixed "
         "sample for all specs. Logits with fixed effects drop FE groups with no outcome variation; the LPM uses "
         "the same sample.", ""]
    for form, term_q in [("quintile", None), ("continuous", "per +1 tract-level SD")]:
        for m in MEASURE_COL:
            head = "Q5 vs Q1" if (m == "coastal" or form == "continuous") else f"Q5 vs {REFERENCE[m]}"
            term = term_q or ("Q5 vs Q1" if m == "coastal" else f"Q5 vs {REFERENCE[m]}")
            s = res[(res.measure == m) & (res.flood_form == form) & (res.term == term)]
            what = "top vs bottom quintile" if form == "quintile" else "+1 tract-level SD of the EAL rate"
            L += [f"## {m.capitalize()} flood risk: {what}", "",
                  "| Spec | Logit (a) | Logit (b) | Logit (c) | LPM (a) | LPM (b) | LPM (c) |",
                  "|---|---|---|---|---|---|---|"]
            for spec in range(1, 7):
                cells = []
                for est in ["logit", "LPM"]:
                    for miss in "abc":
                        r = s[(s.spec == spec) & (s.missing == miss) & (s.estimator == est)]
                        cells.append(fmt_cell(r.iloc[0]) if len(r) else "")
                L.append(f"| {SPEC_LABEL[spec]} | " + " | ".join(cells) + " |")
            L.append("")
    s = res[(res.measure == "inland") & (res.flood_form == "quintile") & (res.estimator == "logit")
            ].drop_duplicates(["spec", "missing"])
    L += ["## Sample size and clusters, by specification", "",
          "Identical for every flood measure and flood form (flood risk is never missing among matched "
          "applications), and identical for logit and LPM.", "",
          "| Spec | Missing | N | Denied | Denial rate | Tract clusters | Lenders dropped | Counties dropped | Parameters |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for _, r in s.sort_values(["missing", "spec"]).iterrows():
        L.append(f"| {r.spec} | {r.missing} | {r.N:,} | {r.n_denied:,} | {100 * r.denial_rate:.2f}% | "
                 f"{r.n_clusters:,} | {r.n_lenders_dropped_no_variation} | {r.n_counties_dropped_no_variation} | {r.n_params} |")
    L.append("")
    (TABLES / "denial_models_formatted.md").write_text("\n".join(L))


def main() -> None:
    t0 = time.time()
    d = build_frame()
    print(f"applications: {len(d):,}; denied: {int(d['denied'].sum()):,}; complete cases: {int(d['complete'].sum()):,}; "
          f"tracts: {d['census_tract'].nunique():,}; counties: {d['county_fips'].nunique()}; lenders: {d['lei'].nunique()}",
          flush=True)
    validate(d)
    rows = []
    for m in MEASURE_COL:
        for form in ["quintile", "continuous"]:
            for miss in "abc":
                for spec in range(1, 7):
                    rr = run_one(d, m, form, spec, miss)
                    rows += rr
                    h = [r for r in rr if r["estimator"] == "logit" and r["term"] in
                         ("Q5 vs Q1", "per +1 tract-level SD")]
                    print(f"[{time.time() - t0:6.0f}s] {m:8s} {form:10s} ({miss}) spec {spec}: N={rr[0]['N']:,} "
                          f"G={rr[0]['n_clusters']:,} logit {'Q5vsQ1' if form == 'quintile' else '+1SD'} = "
                          f"{h[0]['estimate_pp']:+.2f} pp [{h[0]['ci_low_pp']:+.2f}, {h[0]['ci_high_pp']:+.2f}] "
                          f"conv={h[0]['converged']}", flush=True)
    res = pd.DataFrame(rows)
    order = ["measure", "flood_form", "estimator", "missing", "missing_label", "spec", "spec_label", "term",
             "estimate_pp", "se_pp", "ci_low_pp", "ci_high_pp", "p_value", "coef", "coef_se", "N", "n_denied",
             "denial_rate", "n_clusters", "clustering", "n_params", "n_lenders_dropped_no_variation",
             "n_counties_dropped_no_variation", "rate_sd_tract", "converged", "iterations"]
    res = res[order]
    res.to_csv(TABLES / "denial_models.csv", index=False)
    write_markdown(res)
    print(f"done in {time.time() - t0:.0f}s; rows: {len(res)}; all logits converged: {bool(res['converged'].all())}")


if __name__ == "__main__":
    sys.exit(main())
