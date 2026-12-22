"""Denial-reason models: does flood risk shift denials toward the property?

Implements output/notes/reason_prespec.md exactly. Reuses the Week 2 estimator
(src/3_models/denial_models.py: build_frame, fit_logit, fit_lpm, cluster_vcov, logit_ames,
flood_block, fe_matrix), which was validated against statsmodels there. That file is
imported, not modified.

Outputs
  output/tables/denial_reason_models.csv      one row per reason x framing x measure x spec x estimator x term
  output/tables/denial_reason_contrast.csv    property-minus-borrower contrast with cross-model covariance
  output/tables/denial_reason_group_rates.csv raw rate and share by flood group (chart data)
  output/figures/fig4_denial_reasons_by_flood_group.png
"""
from __future__ import annotations

import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.special import expit
from scipy.stats import norm

from denial_models import build_frame, cluster_vcov, fe_matrix, fit_logit, fit_lpm, flood_block, logit_ames
from week2_common import FIGS, MEASURE_COL, QLAB, REFERENCE, SEED, TABLES

np.random.seed(SEED)  # nothing below is random; set per project convention
Z95 = norm.ppf(0.975)
CLUSTER_LABEL = "census tract (CR1: G/(G-1)*(N-1)/(N-K))"
REASONS = {  # short name -> (HMDA code, side)
    "collateral": (4, "property"),
    "insufficient_cash": (5, "property"),
    "credit_history": (3, "borrower"),
    "dti": (1, "borrower"),
}
LABEL = {"collateral": "Collateral", "insufficient_cash": "Insufficient cash",
         "credit_history": "Credit history", "dti": "Debt-to-income"}
SPEC_LABEL = {1: "1: flood group only",
              2: "2: + log applicant income, log loan amount",
              3: "3: + log tract income, county FE, lender FE"}
HEADLINE = {"inland": "Q5 vs Q1", "combined": "Q5 vs Q1", "coastal": "Q5 vs None"}
LEVELS = {m: (["None"] if m == "coastal" else []) + QLAB for m in MEASURE_COL}


# ----------------------------------------------------------------------------- data
def frame() -> pd.DataFrame:
    d = build_frame()  # Week 2 frame: 243,952 matched apps, log_inc, log_loan, log_tinc, ...
    for r in REASONS:
        d["rate_" + r] = ((d["denied"] == 1) & (d["reason_" + r] == 1)).astype(float)
        d["share_" + r] = d["reason_" + r].astype(float)
    d["has_reason"] = (d["denied"] == 1) & (d["n_reasons"] > 0)
    return d


def controls(d: pd.DataFrame, spec: int) -> pd.DataFrame:
    """Pre-specified controls. Spec 2: applicant income + loan amount. Spec 3: + tract income (FE added separately)."""
    cols = {}
    if spec >= 2:
        cols["log_inc"] = d["log_inc"].fillna(d["log_inc"].median())
        cols["inc_missing"], cols["inc_nonpos"] = d["inc_missing"], d["inc_nonpos"]
        cols["log_loan"] = d["log_loan"]
    if spec >= 3:
        cols["log_tinc"] = d["log_tinc"].fillna(d["log_tinc"].median())
        cols["tinc_missing"] = d["tinc_missing"]
    X = pd.DataFrame(cols, index=d.index)
    return X.loc[:, X.std() > 0] if len(cols) else X


def drop_no_variation(d: pd.DataFrame, y: str, fe: list[str]) -> tuple[pd.Series, dict]:
    """Outcome-generic version of the Week 2 helper (that one hard-codes `denied`)."""
    keep = pd.Series(True, index=d.index)
    dropped = {f: 0 for f in fe}
    while fe:
        changed = False
        for f in fe:
            mu = d.loc[keep, y].groupby(d.loc[keep, f]).transform("mean")
            bad = (mu == 0) | (mu == 1)
            if bad.any():
                dropped[f] += d.loc[keep][bad][f].nunique()
                keep.loc[bad[bad].index] = False
                changed = True
        if not changed:
            break
    return keep, dropped


def design(sub: pd.DataFrame, m: str, spec: int):
    F = flood_block(sub, m, "quintile")
    C = controls(sub, spec)
    D = pd.concat([pd.Series(1.0, index=sub.index, name="const"), F, C], axis=1)
    blocks, names = [sp.csr_matrix(D.to_numpy())], list(D.columns)
    dup = []
    if spec >= 3:
        seen = {}
        for f in ["county_fips", "lei"]:
            M, nm = fe_matrix(sub[f])
            Mc = M.tocsc()
            keepc = []
            for j in range(Mc.shape[1]):
                sig = hash(Mc.indices[Mc.indptr[j]:Mc.indptr[j + 1]].tobytes())
                if sig in seen:  # FE dummy identical to an earlier FE dummy (e.g. a county served by one lender)
                    dup.append(f"{nm[j]} == {seen[sig]}")
                    continue
                seen[sig] = nm[j]
                keepc.append(j)
            blocks.append(Mc[:, keepc].tocsr())
            names += [nm[j] for j in keepc]
    return (sp.hstack(blocks, format="csr"), names, list(range(1, 1 + F.shape[1])), list(F.columns), dup)


# ----------------------------------------------------------------------------- influence functions
def ame_grads(X, b, fcols):
    """Gradient of each discrete-change AME (vs reference) w.r.t. b; matches logit_ames()."""
    N = X.shape[0]
    base = X @ b - X[:, fcols] @ b[fcols]
    mask = np.ones(X.shape[1]); mask[fcols] = 0
    Xb = (X @ sp.diags(mask)).tocsr()
    f0 = expit(base) * (1 - expit(base))
    out = {}
    for j in fcols:
        Fj = expit(base + b[j]); fj = Fj * (1 - Fj)
        g = (Xb.T @ (fj - f0)) / N
        g[j] += fj.mean()
        out[j] = g
    return out


def cluster_if(X, resid, Hinv, grad, cl) -> pd.Series:
    """Per-tract influence of an AME: grad' H^-1 sum_{i in g} x_i r_i."""
    w = X @ (Hinv @ grad)  # n-vector: x_i' H^-1 grad
    return pd.Series(w * resid, index=cl).groupby(level=0).sum()


# ----------------------------------------------------------------------------- one model
def run(d: pd.DataFrame, reason: str, framing: str, m: str, spec: int):
    y_col = f"{framing}_{reason}"
    base = d if framing == "rate" else d[d["has_reason"]]
    base = base.reset_index(drop=True)
    rows, ifs = [], {}
    for est in ["logit", "LPM"]:
        if est == "logit" and spec >= 3:
            keep, dropped = drop_no_variation(base, y_col, ["county_fips", "lei"])
        else:
            keep, dropped = pd.Series(True, index=base.index), {"county_fips": 0, "lei": 0}
        n_sep = 0
        if est == "logit" and spec >= 2:
            # deviation (logged in reason_prespec.md): rows whose missing-value indicator perfectly predicts the
            # outcome are dropped, as fixest does for separated observations; they carry no information on flood terms
            inds = ["inc_missing", "inc_nonpos"] + (["tinc_missing"] if spec >= 3 else [])
            changed = True
            while changed:
                changed = False
                for c in inds:
                    on = keep & (base[c] == 1)
                    if on.any() and base.loc[on, y_col].nunique() == 1:
                        n_sep += int(on.sum()); keep &= ~on; changed = True
                if changed and spec >= 3:
                    k2, _ = drop_no_variation(base[keep], y_col, ["county_fips", "lei"])
                    keep.loc[k2.index] &= k2
        sub = base[keep].reset_index(drop=True)
        if est == "logit" and spec >= 3:  # counts from the final estimation sample
            dropped = {f: base[f].nunique() - sub[f].nunique() for f in ["county_fips", "lei"]}
        X, names, fcols, fnames, dup = design(sub, m, spec)
        y = sub[y_col].to_numpy(float)
        cl = sub["census_tract"].to_numpy()
        grp = sub["grp_" + m]
        top_events = int(y[grp.to_numpy() == "Q5"].sum())
        top_denials = int(sub.loc[grp == "Q5", "denied"].sum())
        common = dict(reason=reason, hmda_code=REASONS[reason][0], side=REASONS[reason][1], framing=framing,
                      measure=m, spec=spec, spec_label=SPEC_LABEL[spec], estimator=est, N=len(y),
                      n_events=int(y.sum()), n_denials=int(sub["denied"].sum()),
                      n_clusters=sub["census_tract"].nunique(), clustering=CLUSTER_LABEL,
                      n_lenders_dropped=dropped["lei"], n_counties_dropped=dropped["county_fips"],
                      n_params=X.shape[1], n_rows_dropped_separation=n_sep,
                      fe_duplicates_dropped="; ".join(dup), top_group_N=int((grp == "Q5").sum()),
                      top_group_denials=top_denials, top_group_events=top_events)
        if est == "logit":
            b, Hinv, r, iters, conv = fit_logit(X, y)
            V, G = cluster_vcov(X, r, Hinv, cl)
            res = logit_ames(X, b, V, fcols, "quintile", m == "coastal")
            grads = ame_grads(X, b, fcols)
            for a in res:
                term = a["term"] if isinstance(a["term"], str) else f"{names[a['term']]} vs {REFERENCE[m]}"
                rows.append(dict(common, term=term, estimate_pp=100 * a["ame"], se_pp=100 * a["se"],
                                 ci_low_pp=100 * (a["ame"] - Z95 * a["se"]), ci_high_pp=100 * (a["ame"] + Z95 * a["se"]),
                                 p_value=2 * norm.sf(abs(a["ame"] / a["se"])), converged=conv, iterations=iters))
            # influence functions for the contrast (headline term)
            j5 = fcols[fnames.index("Q5")]
            g = grads[j5]  # headline: Q5 vs reference (Q1; "None" for coastal)
            ifs["logit"] = cluster_if(X, r, Hinv, g, cl)
        else:
            bl, Hl, rl = fit_lpm(X, y)
            Vl, G = cluster_vcov(X, rl, Hl, cl)
            terms = [(f"{names[j]} vs {REFERENCE[m]}", bl[j], np.sqrt(Vl[j, j])) for j in fcols]
            if m == "coastal":
                i1, i5 = fcols[fnames.index("Q1")], fcols[fnames.index("Q5")]
                terms.append(("Q5 vs Q1", bl[i5] - bl[i1], np.sqrt(Vl[i5, i5] + Vl[i1, i1] - 2 * Vl[i5, i1])))
            for term, e, se in terms:
                rows.append(dict(common, term=term, estimate_pp=100 * e, se_pp=100 * se,
                                 ci_low_pp=100 * (e - Z95 * se), ci_high_pp=100 * (e + Z95 * se),
                                 p_value=2 * norm.sf(abs(e / se)), converged=True, iterations=1))
            j5 = fcols[fnames.index("Q5")]
            gl = np.zeros(X.shape[1]); gl[j5] = 1.0
            ifs["LPM"] = cluster_if(X, rl, Hl, gl, cl)
    return rows, ifs


def contrast(ifs: dict, est: dict) -> dict:
    """Δ = (coll + cash) - (credit + dti), headline term, cross-model cluster covariance (G/(G-1))."""
    w = {"collateral": 1, "insufficient_cash": 1, "credit_history": -1, "dti": -1}
    M = pd.concat({r: ifs[r] for r in w}, axis=1).fillna(0.0)
    G = len(M)
    S = (M.T @ M).to_numpy() * G / (G - 1)
    wv = np.array([w[r] for r in M.columns])
    delta = sum(w[r] * est[r] for r in w)
    se = float(np.sqrt(wv @ S @ wv))
    # individual SEs from the same matrix, for a consistency check against the per-model delta-method SE
    return dict(delta_pp=100 * delta, se_pp=100 * se, ci_low_pp=100 * (delta - Z95 * se),
                ci_high_pp=100 * (delta + Z95 * se), p_value=2 * norm.sf(abs(delta / se)), n_clusters_union=G,
                **{f"se_check_{r}": 100 * float(np.sqrt(S[i, i])) for i, r in enumerate(M.columns)})


# ----------------------------------------------------------------------------- raw group rates (chart data)
def group_rates(d: pd.DataFrame) -> pd.DataFrame:
    out = []
    for m in MEASURE_COL:
        for framing in ["rate", "share"]:
            base = d if framing == "rate" else d[d["has_reason"]]
            for g in LEVELS[m]:
                s = base[base["grp_" + m] == g]
                for r in REASONS:
                    k, n = s[f"{framing}_{r}"].sum(), len(s)
                    p = k / n
                    z2 = Z95 ** 2
                    c = (p + z2 / (2 * n)) / (1 + z2 / n)
                    h = Z95 * np.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
                    out.append(dict(measure=m, framing=framing, group=g, reason=r, side=REASONS[r][1],
                                    N=n, n_denials=int(s["denied"].sum()), n_events=int(k),
                                    pct=100 * p, ci_low=100 * (c - h), ci_high=100 * (c + h)))
    return pd.DataFrame(out)


def chart(gr: pd.DataFrame) -> None:
    style = {"collateral": ("#eb6834", "-", "o"), "insufficient_cash": ("#e87ba4", "-", "s"),
             "credit_history": ("#2a78d6", "--", "^"), "dti": ("#6250d6", "--", "D")}
    ink, ink2, grid = "#0b0b0b", "#52514e", "#e4e3df"
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.6), sharex="col")
    titles = {"inland": "Inland flooding", "coastal": "Coastal flooding", "combined": "Inland + coastal"}
    for ci, m in enumerate(MEASURE_COL):
        for ri, framing in enumerate(["rate", "share"]):
            ax = axes[ri, ci]
            sub = gr[(gr.measure == m) & (gr.framing == framing)]
            x = np.arange(len(LEVELS[m]))
            for r, (col, ls, mk) in style.items():
                s = sub[sub.reason == r].set_index("group").loc[LEVELS[m]]
                ax.fill_between(x, s.ci_low, s.ci_high, color=col, alpha=0.12, linewidth=0)
                ax.plot(x, s.pct, color=col, ls=ls, lw=2, marker=mk, ms=6,
                        markeredgecolor="white", markeredgewidth=1.2,
                        label=f"{LABEL[r]} ({REASONS[r][1]})")
            ax.set_xticks(x, LEVELS[m])
            ax.spines[["top", "right"]].set_visible(False)
            ax.spines[["left", "bottom"]].set_color(ink2)
            ax.tick_params(colors=ink2, labelsize=9)
            ax.yaxis.grid(True, color=grid, lw=0.8)
            ax.set_axisbelow(True)
            ax.set_ylim(bottom=0)
            if ri == 0:
                ax.set_title(titles[m], fontsize=11, color=ink, loc="left")
            if ci == 0:
                ax.set_ylabel("Denied citing reason,\nper 100 applications" if framing == "rate"
                              else "Share of denials citing reason (%)", fontsize=9, color=ink2)
            if ri == 1:
                n5 = int(sub[(sub.group == "Q5")].n_denials.iloc[0])
                ax.set_xlabel(f"Flood-risk group (Q5: {n5:,} denials)", fontsize=8.5, color=ink2)
    h, l = axes[0, 0].get_legend_handles_labels()
    fig.tight_layout(rect=(0, 0.02, 1, 0.88), h_pad=3.0)
    fig.legend(h, l, loc="upper left", ncol=4, frameon=False, fontsize=9, bbox_to_anchor=(0.01, 0.935))
    fig.suptitle("Denial reasons by tract flood risk, California 2024",
                 fontsize=12.5, color=ink, x=0.01, ha="left", y=0.995)
    fig.text(0.01, 0.955, "Property reasons: solid, warm colors.  Borrower reasons: dashed, cool colors.",
             fontsize=9.5, color=ink2)
    y_top = axes[0, 0].get_position().y1
    y_bot = axes[1, 0].get_position().y1
    fig.text(0.01, y_top + 0.035, "Top row: rate over ALL applications (primary)", fontsize=10, color=ink, weight="bold")
    fig.text(0.01, y_bot + 0.035, "Bottom row: share among denials only (descriptive; conditions on being denied)",
             fontsize=10, color=ink, weight="bold")
    fig.text(0.01, -0.01, "Raw (unadjusted) percentages with Wilson 95% bands. Coastal 'None' = tracts with no coastal "
             "risk; Q1-Q5 = quintiles among tracts with any coastal risk. Model estimates: output/tables/denial_reason_models.csv.",
             fontsize=7.5, color=ink2)
    fig.savefig(FIGS / "fig4_denial_reasons_by_flood_group.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------------------------------------- main
def main() -> None:
    t0 = time.time()
    d = frame()
    print(f"applications {len(d):,}; denied {int(d.denied.sum()):,}; denials with a reason {int(d.has_reason.sum()):,}; "
          f"tracts {d.census_tract.nunique():,}; lenders {d.lei.nunique()}", flush=True)
    for r in REASONS:
        print(f"  events: rate_{r} = {int(d['rate_' + r].sum()):,}", flush=True)
    gr = group_rates(d)
    gr.to_csv(TABLES / "denial_reason_group_rates.csv", index=False)
    chart(gr)

    rows, crows = [], []
    for framing in ["rate", "share"]:
        for m in MEASURE_COL:
            for spec in (1, 2, 3):
                ifs = {"logit": {}, "LPM": {}}
                est = {"logit": {}, "LPM": {}}
                for r in REASONS:
                    rr, iff = run(d, r, framing, m, spec)
                    rows += rr
                    for e in ("logit", "LPM"):
                        ifs[e][r] = iff[e]
                        hr = [x for x in rr if x["estimator"] == e and x["term"] == HEADLINE[m]][0]
                        est[e][r] = hr["estimate_pp"] / 100
                    h = [x for x in rr if x["estimator"] == "logit" and x["term"] == HEADLINE[m]][0]
                    print(f"[{time.time() - t0:5.0f}s] {framing:5s} {m:8s} s{spec} {r:17s} N={h['N']:>7,} events={h['n_events']:>5,} "
                          f"G={h['n_clusters']:,} lenders_dropped={h['n_lenders_dropped']:>3} {HEADLINE[m]}: "
                          f"{h['estimate_pp']:+.3f} [{h['ci_low_pp']:+.3f}, {h['ci_high_pp']:+.3f}] conv={h['converged']}",
                          flush=True)
                for e in ("logit", "LPM"):
                    c = contrast(ifs[e], est[e])
                    crows.append(dict(framing=framing, measure=m, spec=spec, spec_label=SPEC_LABEL[spec],
                                      estimator=e, term=HEADLINE[m], primary=(framing == "rate" and spec == 3 and e == "logit"),
                                      **c))
                    if e == "logit":
                        print(f"        CONTRAST property-borrower {framing} {m} s{spec}: {c['delta_pp']:+.3f} pp "
                              f"[{c['ci_low_pp']:+.3f}, {c['ci_high_pp']:+.3f}] p={c['p_value']:.3f}", flush=True)
    res = pd.DataFrame(rows)
    res.to_csv(TABLES / "denial_reason_models.csv", index=False)
    con = pd.DataFrame(crows)
    con["bonferroni_threshold"] = 0.05 / 3
    con.to_csv(TABLES / "denial_reason_contrast.csv", index=False)

    # consistency check: contrast-matrix SE vs per-model delta-method SE (should agree to ~(N-1)/(N-K))
    chk = []
    for _, c in con[con.estimator == "logit"].iterrows():
        for r in REASONS:
            s = res[(res.framing == c.framing) & (res.measure == c.measure) & (res.spec == c.spec)
                    & (res.estimator == "logit") & (res.reason == r) & (res.term == c.term)].se_pp.iloc[0]
            chk.append(abs(c[f"se_check_{r}"] / s - 1))
    print(f"SE consistency (influence-function vs delta method): max rel diff {max(chk):.4f}")
    print(f"done in {time.time() - t0:.0f}s; model rows {len(res)}; all logits converged: "
          f"{bool(res[res.estimator == 'logit'].converged.all())}")


if __name__ == "__main__":
    main()
