"""Week 2, Part A diagnostic: how much tract flood-risk variation survives county FE?

Across the 9,106 NRI tracts (one observation per tract), for each flood measure
(inland IFLD_ALRB, coastal CFLD_ALRB with "Not Applicable" set to 0, combined =
inland + coastal; see week2_common.MEASURE_COL):

  1. R^2 from regressing the measure on county dummies. With a full set of group
     dummies, OLS fitted values are the county means, so R^2 = between-county SS
     / total SS. Computed directly and checked against an explicit lstsq fit.
  2. Per county: number of tracts and the within-county mean and spread.
  3. Share of total variance within vs between counties (= 1 - R^2, R^2).

The application-weighted decomposition (each tract weighted by its number of
sample applications, which is what a county-FE denial model sees) is reported
alongside as a secondary row. Read-only with respect to all existing outputs.

Outputs: output/tables/flood_variance_decomposition.csv,
         output/tables/flood_risk_by_county.csv
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from week2_common import MEASURE_COL, TABLES, load_applications, load_tracts


def decompose(y: pd.Series, g: pd.Series, w: pd.Series) -> dict:
    ybar = np.average(y, weights=w)
    gmean = (y * w).groupby(g).transform("sum") / w.groupby(g).transform("sum")
    total = float((w * (y - ybar) ** 2).sum())
    within = float((w * (y - gmean) ** 2).sum())
    between = float((w * (gmean - ybar) ** 2).sum())
    assert np.isclose(total, within + between, rtol=1e-9)
    return {"total_ss": total, "between_ss": between, "within_ss": within,
            "r2_on_county_dummies": between / total,
            "between_county_share": between / total, "within_county_share": within / total,
            "total_sd": np.sqrt(total / w.sum()),
            "pooled_within_county_sd": np.sqrt(within / w.sum())}


def lstsq_r2(y: np.ndarray, g: pd.Series) -> float:
    """R^2 from an explicit OLS of y on a full set of county dummies (no intercept)."""
    D = pd.get_dummies(g).to_numpy(dtype=float)
    beta, *_ = np.linalg.lstsq(D, y, rcond=None)
    resid = y - D @ beta
    return 1 - (resid @ resid) / ((y - y.mean()) @ (y - y.mean()))


def main() -> None:
    t = load_tracts()
    assert len(t) == 9106
    napp = load_applications().groupby("census_tract").size()
    t["n_apps"] = t["tract_fips"].map(napp).fillna(0).astype(int)
    g = t["county_fips"]
    print(f"tracts: {len(t):,}; counties: {g.nunique()}; tracts with >=1 application: "
          f"{(t['n_apps'] > 0).sum():,}; applications: {t['n_apps'].sum():,}")

    rows = []
    for m, col in MEASURE_COL.items():
        y = t[col].astype(float)
        assert y.notna().all(), m
        for weighting, w in [("tracts, unweighted (primary)", pd.Series(1.0, index=t.index)),
                             ("tracts weighted by n applications", t["n_apps"].astype(float))]:
            r = decompose(y, g, w)
            if weighting.startswith("tracts, unweighted"):
                r_ls = lstsq_r2(y.to_numpy(), g)
                assert np.isclose(r_ls, r["r2_on_county_dummies"], atol=1e-10), (m, r_ls)
            rows.append({"measure": m, "column": col, "weighting": weighting,
                         "n_tracts": int((w > 0).sum()), "n_counties": int(g[w > 0].nunique()), **r})
    dec = pd.DataFrame(rows)
    dec.to_csv(TABLES / "flood_variance_decomposition.csv", index=False)
    print("\nVariance decomposition (R^2 on county dummies = between-county share):")
    print(dec[["measure", "weighting", "n_tracts", "n_counties", "r2_on_county_dummies",
               "within_county_share", "total_sd", "pooled_within_county_sd"]]
          .to_string(index=False, float_format=lambda v: f"{v:.4g}"))

    out = []
    for m, col in MEASURE_COL.items():
        y = t[col].astype(float)
        c = t.assign(y=y).groupby("county_fips").agg(
            county_name=("COUNTY", "first"), n_tracts=("y", "size"), n_apps=("n_apps", "sum"),
            mean=("y", "mean"), sd=("y", "std"), min=("y", "min"),
            p25=("y", lambda s: s.quantile(.25)), median=("y", "median"),
            p75=("y", lambda s: s.quantile(.75)), max=("y", "max"),
            n_tracts_positive=("y", lambda s: int((s > 0).sum())))
        c["iqr"] = c["p75"] - c["p25"]
        c["cv"] = c["sd"] / c["mean"]
        c.insert(0, "measure", m)
        out.append(c.reset_index())
    byc = pd.concat(out, ignore_index=True)
    byc.to_csv(TABLES / "flood_risk_by_county.csv", index=False)

    inl = byc[byc["measure"] == "inland"].sort_values("mean", ascending=False)
    cols = ["county_name", "n_tracts", "n_apps", "mean", "sd", "p25", "p75", "min", "max"]
    fmt = lambda v: f"{v:.3g}"
    print("\nInland (IFLD_ALRB): top 10 counties by mean\n" + inl[cols].head(10).to_string(index=False, float_format=fmt))
    print("\nInland (IFLD_ALRB): bottom 10 counties by mean\n" + inl[cols].tail(10).to_string(index=False, float_format=fmt))
    print(f"\nCounties with a single tract (no within-county variation): "
          f"{', '.join(inl.loc[inl['n_tracts'] == 1, 'county_name'])}")
    co = byc[byc["measure"] == "coastal"]
    print(f"Coastal: counties with any tract > 0: {(co['n_tracts_positive'] > 0).sum()} of {len(co)}")


if __name__ == "__main__":
    main()
