"""Step 1: how much tract-level flood-risk variation survives county fixed effects?

For each flood measure, regress the tract value on county dummies across the
9,106 NRI tracts (unweighted, one obs per tract) and report R^2 (= between-county
share of variance). Also report the application-weighted version, which is what
the denial models actually see, and a per-county table of within-county spread.

Outputs: output/tables/fe_diagnostic_r2.csv, output/tables/fe_diagnostic_by_county.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from week2_common import MEASURE_COL, TABLES, load_applications, load_tracts


def r2_on_groups(y: pd.Series, g: pd.Series, w: pd.Series | None = None) -> dict:
    w = pd.Series(1.0, index=y.index) if w is None else w
    ybar = np.average(y, weights=w)
    gm = (y * w).groupby(g).transform("sum") / w.groupby(g).transform("sum")
    tss = float((w * (y - ybar) ** 2).sum())
    wss = float((w * (y - gm) ** 2).sum())
    return {"r2_between_county": 1 - wss / tss, "within_county_share": wss / tss,
            "total_ss": tss, "within_ss": wss}


def main() -> None:
    t = load_tracts()
    print(f"tracts: {len(t):,}; counties: {t['county_fips'].nunique()}")
    apps = load_applications()
    napp = apps.groupby("census_tract").size()
    t["n_apps"] = t["tract_fips"].map(napp).fillna(0).astype(int)

    rows = []
    variants = []
    for m, col in MEASURE_COL.items():
        variants += [(m, "rate", col, t.index)]
        variants += [(m, "tract percentile rank", col, t.index)]
    variants += [("coastal", "rate, tracts with >0 only", "CFLD_ALRB0", t.index[t["CFLD_ALRB0"] > 0])]
    variants += [("coastal", "any coastal risk (0/1)", "CFLD_ALRB0", t.index)]
    for m, form, col, idx in variants:
        sub = t.loc[idx]
        y = sub[col].astype(float)
        if form == "tract percentile rank":
            y = y.rank(pct=True)
        if form.startswith("any"):
            y = (y > 0).astype(float)
        for weighting, w in [("tracts (unweighted)", None), ("applications (weighted by n apps)", sub["n_apps"].astype(float))]:
            r = r2_on_groups(y, sub["county_fips"], w)
            rows.append({"measure": m, "form": form, "weighting": weighting, "n_tracts": len(sub),
                         "n_counties": sub["county_fips"].nunique(), **r})
    r2 = pd.DataFrame(rows)
    r2.to_csv(TABLES / "fe_diagnostic_r2.csv", index=False)
    print("\nR^2 of flood measure on county dummies:\n" +
          r2[["measure", "form", "weighting", "n_tracts", "n_counties", "r2_between_county",
              "within_county_share"]].to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    # Per-county within spread and contribution to total within-county variation
    out = []
    for m, col in MEASURE_COL.items():
        y = t[col].astype(float)
        dev2 = (y - y.groupby(t["county_fips"]).transform("mean")) ** 2
        g = t.assign(y=y, dev2=dev2).groupby("county_fips")
        c = g.agg(county_name=("COUNTY", "first"), n_tracts=("y", "size"), n_apps=("n_apps", "sum"),
                  mean=("y", "mean"), sd=("y", "std"), min=("y", "min"),
                  p25=("y", lambda s: s.quantile(.25)), p75=("y", lambda s: s.quantile(.75)),
                  max=("y", "max"), within_ss=("dev2", "sum"))
        c["share_of_statewide_within_ss"] = c["within_ss"] / c["within_ss"].sum()
        grp = t.groupby(["county_fips", "grp_" + m]).size().unstack(fill_value=0)
        c["n_distinct_groups"] = (grp > 0).sum(axis=1)
        c.insert(0, "measure", m)
        out.append(c.reset_index())
        top = c.sort_values("share_of_statewide_within_ss", ascending=False)
        print(f"\n[{m}] counties with 1 tract: {(c['n_tracts'] == 1).sum()}; "
              f"counties covering only one {m} group: {(c['n_distinct_groups'] <= 1).sum()}")
        print(f"[{m}] top-5 counties' share of statewide within-county SS: "
              f"{top['share_of_statewide_within_ss'].head(5).sum():.3f}; top-10: "
              f"{top['share_of_statewide_within_ss'].head(10).sum():.3f}")
        print(top[["county_name", "n_tracts", "n_apps", "mean", "sd", "share_of_statewide_within_ss"]]
              .head(8).to_string(float_format=lambda v: f"{v:.3g}"))
    pd.concat(out).to_csv(TABLES / "fe_diagnostic_by_county.csv", index=False)


if __name__ == "__main__":
    main()
