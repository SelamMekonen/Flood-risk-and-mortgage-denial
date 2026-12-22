"""Descriptive denial rates and denial-reason composition by flood-risk group.

Flood measure (decided with the author): NRI v1.20 Expected Annual Loss RATE for
buildings (`*_ALRB`, expected annual fraction of building value lost).
  - inland   : IFLD_ALRB  (Inland Flooding = riverine/fluvial + pluvial; NRI v1.20
               no longer publishes a riverine-only hazard)
  - coastal  : CFLD_ALRB  (NA for tracts in non-coastal counties -> treated as 0)
  - combined : IFLD_ALRB + CFLD_ALRB (coastal NA -> 0)

Groups are computed over TRACTS (all 9,106 NRI CA tracts, one weight per tract),
then applied to applications:
  - inland, combined : tract quintiles (Q1 lowest .. Q5 highest)
  - coastal          : "None" (ALRB == 0 or NA) + quintiles over tracts with ALRB > 0

Outputs: output/tables/*.csv, output/figures/*.png
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from hmda_codes import DENIAL_REASON_SHORT, REASON_GROUP

SEED = 20241113  # no randomness is used below; set for any future resampling
np.random.seed(SEED)

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
TABLES = ROOT / "output" / "tables"
FIGS = ROOT / "output" / "figures"

MEASURES = {
    "inland": "IFLD_ALRB",
    "coastal": "CFLD_ALRB",
    "combined": "FLD_ALRB_COMBINED",
}
LABELS = {
    "inland": "Inland flooding (riverine + pluvial)",
    "coastal": "Coastal flooding",
    "combined": "Inland + coastal",
}
COLORS = {"inland": "#2a78d6", "coastal": "#eb6834", "combined": "#52514e"}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
REASONS = list(DENIAL_REASON_SHORT.values())


def wilson(k: np.ndarray, n: np.ndarray, z: float = 1.96):
    k, n = np.asarray(k, float), np.asarray(n, float)
    p = np.where(n > 0, k / np.maximum(n, 1), np.nan)
    den = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / den
    return c - h, c + h


def build_tract_groups(tracts: pd.DataFrame) -> pd.DataFrame:
    t = tracts[tracts["nri_acs"] != "right_only"].copy()  # NRI tracts only (9,106)
    t["CFLD_ALRB0"] = t["CFLD_ALRB"].fillna(0.0)
    t["FLD_ALRB_COMBINED"] = t["IFLD_ALRB"] + t["CFLD_ALRB0"]
    qlab = [f"Q{i}" for i in range(1, 6)]
    t["grp_inland"] = pd.qcut(t["IFLD_ALRB"], 5, labels=qlab)
    t["grp_combined"] = pd.qcut(t["FLD_ALRB_COMBINED"], 5, labels=qlab)
    pos = t["CFLD_ALRB0"] > 0
    t["grp_coastal"] = "None"
    t.loc[pos, "grp_coastal"] = pd.qcut(t.loc[pos, "CFLD_ALRB0"], 5, labels=qlab).astype(str)
    t["grp_coastal"] = pd.Categorical(t["grp_coastal"], ["None"] + qlab, ordered=True)
    for m in MEASURES:
        print(f"\n[tract groups] {m}:\n{t['grp_' + m].value_counts(sort=False).to_string()}")
    # Bin edges
    edges = []
    for m, col in MEASURES.items():
        c = "CFLD_ALRB0" if m == "coastal" else col
        e = t.groupby("grp_" + m, observed=False)[c].agg(["min", "max", "median", "size"])
        e.insert(0, "measure", m)
        edges.append(e.reset_index().rename(columns={"grp_" + m: "group", "size": "n_tracts"}))
    pd.concat(edges).to_csv(TABLES / "flood_group_bin_edges.csv", index=False)
    return t


def group_table(df: pd.DataFrame, t: pd.DataFrame, m: str) -> pd.DataFrame:
    g = "grp_" + m
    a = df.groupby(g, observed=False).agg(
        n_applications=("denied", "size"),
        n_tracts_with_apps=("census_tract", "nunique"),
        n_denied=("denied", "sum"),
        denial_rate=("denied", "mean"),
        median_applicant_income_usd=("income_usd", "median"),
        median_tract_income_app_weighted=("acs_median_hh_income", "median"),
    )
    tt = t.groupby(g, observed=False).agg(
        n_tracts=("tract_fips", "size"),
        median_tract_income_tract_weighted=("acs_median_hh_income", "median"),
    )
    out = tt.join(a)
    lo, hi = wilson(out["n_denied"], out["n_applications"])
    out["denial_rate_ci_lo"], out["denial_rate_ci_hi"] = lo, hi
    out.index.name = "group"
    out = out.reset_index()
    out.insert(0, "measure", m)
    return out


def reason_table(df: pd.DataFrame, m: str) -> pd.DataFrame:
    g = "grp_" + m
    den = df[(df["denied"] == 1) & (df["n_reasons"] > 0)]
    flags = [f"reason_{r}" for r in REASONS]
    den = den.assign(
        reason_property_or_insurance=(den["reason_collateral"] | den["reason_mortgage_insurance_denied"]).astype(int),
        reason_borrower_credit=den[[f"reason_{r}" for r, gname in REASON_GROUP.items()
                                    if gname == "borrower credit"]].max(axis=1),
    )
    flags += ["reason_property_or_insurance", "reason_borrower_credit"]
    agg = den.groupby(g, observed=False)[flags].agg(["sum", "mean"])
    n = den.groupby(g, observed=False).size().rename("n_denied_with_reason")
    long = []
    for f in flags:
        k = agg[(f, "sum")]
        lo, hi = wilson(k.values, n.values)
        long.append(pd.DataFrame({"measure": m, "group": k.index.astype(str), "reason": f.replace("reason_", ""),
                                  "n_denied_with_reason": n.values, "n_citing": k.values,
                                  "share_citing": agg[(f, "mean")].values, "ci_lo": lo, "ci_hi": hi}))
    return pd.concat(long, ignore_index=True)


def primary_reason_table(df: pd.DataFrame, m: str) -> pd.DataFrame:
    g = "grp_" + m
    den = df[(df["denied"] == 1) & (df["n_reasons"] > 0)].copy()
    code = pd.to_numeric(den["denial_reason_1"], errors="coerce").map(DENIAL_REASON_SHORT)
    ct = pd.crosstab(den[g], code, normalize="index")
    ct = ct.reindex(columns=REASONS, fill_value=0)
    ct.insert(0, "n_denied_with_reason", den.groupby(g, observed=False).size())
    ct.index.name = "group"
    ct = ct.reset_index()
    ct.insert(0, "measure", m)
    return ct


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.yaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def bar_panel(ax, tab, m, ycol, lo, hi, ylabel, title, fmt="{:.1%}"):
    x = np.arange(len(tab))
    y = tab[ycol].values
    ax.bar(x, y, width=0.62, color=COLORS[m], edgecolor="white", linewidth=2)
    ax.errorbar(x, y, yerr=[y - tab[lo].values, tab[hi].values - y], fmt="none",
                ecolor=INK, elinewidth=1, capsize=3)
    for xi, yi, hv in zip(x, y, tab[hi].values):
        ax.text(xi, hv, " " + fmt.format(yi), ha="center", va="bottom", fontsize=8, color=INK2)
    ax.set_xticks(x, tab["group"].astype(str))
    ax.set_title(title, fontsize=10.5, color=INK, loc="left")
    ax.set_ylabel(ylabel, fontsize=9, color=INK2)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    style(ax)


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGS.mkdir(parents=True, exist_ok=True)
    tracts = pd.read_parquet(PROC / "tracts.parquet")
    df = pd.read_parquet(PROC / "hmda_nri_joined.parquet")
    print(f"joined applications: {df.shape}; with NRI match: {df['nri_match'].sum():,}")

    t = build_tract_groups(tracts)
    gcols = ["tract_fips", "FLD_ALRB_COMBINED", "CFLD_ALRB0"] + [f"grp_{m}" for m in MEASURES]
    df = df[df["nri_match"]].merge(t[gcols], left_on="census_tract", right_on="tract_fips",
                                   how="left", suffixes=("", "_t"))
    print(f"analysis applications (matched tracts only): {len(df):,}; "
          f"denied {df['denied'].sum():,}; denied with >=1 reported reason "
          f"{((df['denied'] == 1) & (df['n_reasons'] > 0)).sum():,}")

    # ---- Group tables ----
    gt = pd.concat([group_table(df, t, m) for m in MEASURES], ignore_index=True)
    gt.to_csv(TABLES / "denial_rate_by_flood_group.csv", index=False)
    print("\nDenial rate by flood group:\n" + gt.to_string(index=False, float_format=lambda v: f"{v:,.4f}"))

    # ---- Reason composition ----
    rt = pd.concat([reason_table(df, m) for m in MEASURES], ignore_index=True)
    rt.to_csv(TABLES / "denial_reasons_by_flood_group_long.csv", index=False)
    wide = rt.pivot_table(index=["measure", "group", "n_denied_with_reason"], columns="reason",
                          values="share_citing", sort=False).reset_index()
    wide = wide[["measure", "group", "n_denied_with_reason", "property_or_insurance", "collateral",
                 "mortgage_insurance_denied", "borrower_credit"] + [r for r in REASONS
                 if r not in ("collateral", "mortgage_insurance_denied")]]
    wide.to_csv(TABLES / "denial_reasons_by_flood_group.csv", index=False)
    print("\nShare of denied applications citing each reason (any of reasons 1-4):\n"
          + wide.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
    pt = pd.concat([primary_reason_table(df, m) for m in MEASURES], ignore_index=True)
    pt.to_csv(TABLES / "primary_denial_reason_by_flood_group.csv", index=False)

    overall = df[(df["denied"] == 1) & (df["n_reasons"] > 0)]
    ov = pd.DataFrame({"reason": REASONS,
                       "n_citing": [int(overall[f"reason_{r}"].sum()) for r in REASONS],
                       "share_citing": [overall[f"reason_{r}"].mean() for r in REASONS]})
    ov["n_denied_with_reason"] = len(overall)
    ov.to_csv(TABLES / "denial_reasons_overall.csv", index=False)
    print("\nOverall reason shares:\n" + ov.to_string(index=False))

    # ---- Flood risk vs tract income correlation (tract level) ----
    tc = t.dropna(subset=["acs_median_hh_income"])
    rows = []
    for label, col, sub in [
        ("inland EAL rate (IFLD_ALRB)", "IFLD_ALRB", tc),
        ("coastal EAL rate, all tracts, NA->0", "CFLD_ALRB0", tc),
        ("coastal EAL rate, tracts with >0", "CFLD_ALRB0", tc[tc["CFLD_ALRB0"] > 0]),
        ("combined EAL rate", "FLD_ALRB_COMBINED", tc),
        ("inland EAL $ total (IFLD_EALT) [not used]", "IFLD_EALT", tc),
        ("coastal EAL $ total, >0 (CFLD_EALT) [not used]", "CFLD_EALT", tc[tc["CFLD_ALRB0"] > 0]),
        ("inland risk index score (IFLD_RISKS) [not used]", "IFLD_RISKS", tc),
    ]:
        rows.append({"flood_measure": label, "n_tracts": len(sub),
                     "pearson_r": sub[col].corr(sub["acs_median_hh_income"]),
                     "spearman_rho": sub[col].rank().corr(sub["acs_median_hh_income"].rank())})
    # Coastal-any indicator vs income
    rows.append({"flood_measure": "coastal any (>0) indicator", "n_tracts": len(tc),
                 "pearson_r": (tc["CFLD_ALRB0"] > 0).astype(float).corr(tc["acs_median_hh_income"]),
                 "spearman_rho": (tc["CFLD_ALRB0"] > 0).astype(float).rank().corr(tc["acs_median_hh_income"].rank())})
    cor = pd.DataFrame(rows)
    cor.to_csv(TABLES / "flood_income_correlation.csv", index=False)
    print("\nTract-level correlation with ACS median household income:\n" + cor.to_string(index=False))

    # ---- Figure 1: denial rate by group, inland | coastal ----
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, m in zip(axes, ["inland", "coastal"]):
        tab = gt[gt["measure"] == m]
        bar_panel(ax, tab, m, "denial_rate", "denial_rate_ci_lo", "denial_rate_ci_hi",
                  "Denial rate" if m == "inland" else "", LABELS[m])
        ax.set_xlabel("Tract flood-risk group (EAL rate, buildings)" if m == "inland"
                      else "Tract group: None = no coastal risk; Q1–Q5 among tracts with risk",
                      fontsize=8.5, color=INK2)
    fig.suptitle("Home-purchase mortgage denial rate by tract flood risk, California 2024",
                 fontsize=11.5, color=INK, x=0.01, ha="left")
    fig.text(0.01, -0.02, "Bars: share of applications denied; whiskers: Wilson 95% CI. Groups formed over "
             "census tracts (FEMA NRI v1.20), then applied to HMDA applications.", fontsize=7.5, color=INK2)
    fig.tight_layout()
    fig.savefig(FIGS / "fig1_denial_rate_by_flood_group.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    # ---- Figure 2: property/insurance share among denials, inland | coastal ----
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, m in zip(axes, ["inland", "coastal"]):
        tab = rt[(rt["measure"] == m) & (rt["reason"] == "collateral")]
        bar_panel(ax, tab, m, "share_citing", "ci_lo", "ci_hi",
                  "Share of denials citing collateral" if m == "inland" else "", LABELS[m])
    fig.suptitle("Share of denied applications citing collateral, by tract flood risk",
                 fontsize=11.5, color=INK, x=0.01, ha="left")
    fig.text(0.01, -0.02, "Denied applications with at least one reported reason; a denial may cite up to four "
             "reasons. Whiskers: Wilson 95% CI.", fontsize=7.5, color=INK2)
    fig.tight_layout()
    fig.savefig(FIGS / "fig2_collateral_share_by_flood_group.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    # ---- Figure 3: tract income vs inland / coastal risk (tract-level scatter) ----
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    for ax, m, col, sub in [(axes[0], "inland", "IFLD_ALRB", tc),
                            (axes[1], "coastal", "CFLD_ALRB0", tc[tc["CFLD_ALRB0"] > 0])]:
        ax.scatter(sub[col] * 100, sub["acs_median_hh_income"] / 1000, s=6, alpha=0.35,
                   color=COLORS[m], linewidths=0)
        ax.set_title(LABELS[m] + ("" if m == "inland" else " (tracts with risk > 0)"),
                     fontsize=10.5, color=INK, loc="left")
        ax.set_xlabel("Expected annual loss rate, buildings (% of value, log scale)", fontsize=8.5, color=INK2)
        ax.set_xscale("log")
        if m == "inland":
            ax.set_xticks([0.02, 0.05, 0.1, 0.2, 0.5])
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        style(ax)
        ax.xaxis.grid(True, color=GRID, lw=0.8)
    fig.text(0.01, -0.02, "One point per census tract. Log x-axis. ACS top-codes median income at $250,001 "
             "(the row of points at 250).", fontsize=7.5, color=INK2)
    axes[0].set_ylabel("Tract median household income ($000, ACS 2019–23)", fontsize=8.5, color=INK2)
    fig.tight_layout()
    fig.savefig(FIGS / "fig3_flood_risk_vs_tract_income.png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"\nFigures written to {FIGS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
