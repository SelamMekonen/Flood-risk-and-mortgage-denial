"""Week 2 Step 4a: NFIP tract measures and their agreement with NRI.

Implements output/notes/nfip_prespec.md (written before this was run).
Outputs:
  output/tables/nfip_tract_measures.csv     one row per 2020 tract (the 9,106 NRI tracts)
  output/tables/nfip_crosswalk_summary.csv  how claims / policies were placed on 2020 tracts
  output/tables/nfip_nri_correlations.csv   Spearman correlations with NRI loss rates
  output/tables/nfip_any_claim_by_nri_group.csv
Caveat: claims exist only where policies exist, so claims per housing unit reflects insurance
penetration as well as hazard. It is a check on the NRI measure, not a better version of it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from week2_common import MEASURE_COL, QLAB, ROOT, TABLES, load_tracts

RAW = ROOT / "data" / "raw"
REL = RAW / "census_rel"
RESIDENTIAL = {1, 2, 3, 11, 12, 13, 14, 15, 16}
SNAP = pd.Timestamp("2024-07-01", tz="UTC")
CAVEAT = ("Claims exist only where policies exist: claims per housing unit reflects insurance penetration "
          "as well as hazard. A check on the NRI measure, not a better version of it.")


# ----------------------------------------------------------------------------- crosswalk
def crosswalks():
    r20 = pd.read_csv(REL / "tab20_tract20_tract10_st06.txt", sep="|", dtype=str, encoding="utf-8-sig")
    for c in ["AREALAND_TRACT_10", "AREAWATER_TRACT_10", "AREALAND_PART", "AREAWATER_PART"]:
        r20[c] = r20[c].astype(float)
    r20 = r20[r20["GEOID_TRACT_20"].str.startswith("06") & r20["GEOID_TRACT_10"].notna()]
    t20 = set(r20["GEOID_TRACT_20"])
    land = r20["AREALAND_TRACT_10"] > 0
    w = np.where(land, r20["AREALAND_PART"] / r20["AREALAND_TRACT_10"],
                 (r20["AREALAND_PART"] + r20["AREAWATER_PART"]) / (r20["AREALAND_TRACT_10"] + r20["AREAWATER_TRACT_10"]))
    x10 = pd.DataFrame({"t10": r20["GEOID_TRACT_10"], "t20": r20["GEOID_TRACT_20"], "w": w})
    x10 = x10[x10["t10"].str.startswith("06") & (x10["w"] > 0)]
    x10["w"] = x10["w"] / x10.groupby("t10")["w"].transform("sum")  # parts outside CA / rounding
    cols = ["STATE00", "COUNTY00", "TRACT00", "GEOID00", "POP00", "HU00", "PART00", "AREA00", "AREALAND00",
            "STATE10", "COUNTY10", "TRACT10", "GEOID10", "POP10", "HU10", "PART10", "AREA10", "AREALAND10",
            "AREAPT", "AREALANDPT"]
    r00 = pd.read_csv(REL / "ca06trf.txt", header=None, dtype=str, usecols=range(20), names=cols)
    for c in ["AREA00", "AREALAND00", "AREAPT", "AREALANDPT"]:
        r00[c] = r00[c].astype(float)
    land0 = r00["AREALAND00"] > 0
    w0 = np.where(land0, r00["AREALANDPT"] / r00["AREALAND00"], r00["AREAPT"] / r00["AREA00"])
    x00 = pd.DataFrame({"t00": r00["GEOID00"], "t10": r00["GEOID10"], "w0": w0})
    x00 = x00[x00["w0"] > 0]
    x00["w0"] = x00["w0"] / x00.groupby("t00")["w0"].transform("sum")
    x00 = x00.merge(x10, on="t10", how="inner")
    x00 = x00.assign(w=x00["w0"] * x00["w"]).groupby(["t00", "t20"], as_index=False)["w"].sum()
    x00["w"] = x00["w"] / x00.groupby("t00")["w"].transform("sum")
    return t20, x10, x00


def allocate(df: pd.DataFrame, value_cols: list[str], label: str, t20, x10, x00):
    """Place records on 2020 tracts. Returns (tract-level sums, summary rows)."""
    # policies file drops the leading "0" of the state code (11-char block groups); left-pad to 12
    tr = df["censusGeoid"].astype("string").str.zfill(12).str[:11]
    t10, t00 = set(x10["t10"]), set(x00["t00"])
    vint = np.select([tr.isna(), tr.isin(t20), tr.isin(t10), tr.isin(t00)],
                     ["missing code", "2020 tract", "2010 tract", "2000 tract"], "unmatched")
    df = df.assign(tract11=tr, vintage=vint)
    parts = [df[df["vintage"] == "2020 tract"].assign(t20=lambda z: z["tract11"], w=1.0)]
    parts.append(df[df["vintage"] == "2010 tract"].merge(x10, left_on="tract11", right_on="t10"))
    parts.append(df[df["vintage"] == "2000 tract"].merge(x00, left_on="tract11", right_on="t00"))
    a = pd.concat(parts, ignore_index=True)
    for c in value_cols:
        a[c] = a[c] * a["w"]
    sums = a.groupby("t20")[value_cols].sum()
    summ = (df.groupby("vintage")[value_cols].sum()
            .assign(records=df.groupby("vintage").size()).reset_index())
    summ.insert(0, "dataset", label)
    for c in value_cols + ["records"]:
        summ[c + "_share"] = summ[c] / summ[c].sum()
    assert np.isclose(sums[value_cols].sum().sum(),
                      df.loc[df["vintage"].isin(["2020 tract", "2010 tract", "2000 tract"]), value_cols].sum().sum())
    return sums, summ


# ----------------------------------------------------------------------------- inputs
def claims_frame(residential: bool) -> pd.DataFrame:
    c = pd.read_parquet(RAW / "nfip" / "nfip_claims_v3_CA.parquet")
    c = c[c["yearOfLoss"].between(2000, 2024)]
    if residential:
        c = c[c["occupancyType"].isin(RESIDENTIAL)]
    net = c[["netBuildingPaymentAmount", "netContentsPaymentAmount", "netIccPaymentAmount"]].sum(axis=1)
    return c.assign(paid=net, paid_claim=(net > 0).astype(float))


def policies_frame(residential: bool) -> pd.DataFrame:
    p = pd.read_parquet(RAW / "nfip" / "nfip_policies_v3_CA_inforce_20240701.parquet")
    eff = pd.to_datetime(p["policyEffectiveDate"], utc=True)
    term = pd.to_datetime(p["policyTerminationDate"], utc=True)
    canc = pd.to_datetime(p["cancellationDateOfFloodPolicy"], utc=True)
    ok = (eff <= SNAP) & (term > SNAP) & ~(canc.notna() & (canc <= SNAP))
    p = p[ok]
    if residential:
        p = p[p["occupancyType"].isin(RESIDENTIAL)]
    return p.assign(policies=p["policyCount"].astype(float))


def housing_units() -> pd.Series:
    x = pd.read_csv(RAW / "acs" / "acsdt5y2023-b25001.dat", sep="|", dtype=str)
    x = x[x["GEO_ID"].str.startswith("1400000US06")]
    hu = pd.to_numeric(x["B25001_E001"], errors="coerce")
    return pd.Series(hu.where(hu >= 0).values, index=x["GEO_ID"].str[-11:].values, name="housing_units")


def groups(s: pd.Series) -> pd.Series:
    g = pd.Series("missing", index=s.index, dtype=object)
    g[s == 0] = "None"
    pos = s > 0
    g[pos] = pd.qcut(s[pos], 5, labels=QLAB).astype(str)
    return g


# ----------------------------------------------------------------------------- main
def main():
    t = load_tracts().set_index("tract_fips")
    t20, x10, x00 = crosswalks()
    print(f"2020 CA tracts in relationship file: {len(t20):,}; NRI tracts not in it: {len(set(t.index) - t20)}")
    hu = housing_units()
    out = pd.DataFrame(index=t.index)
    out["county_fips"] = t["county_fips"]
    out["housing_units"] = hu.reindex(out.index)
    summaries = []
    for res in [True, False]:
        sfx = "" if res else "_allocc"
        cl = claims_frame(res)
        cs, s1 = allocate(cl, ["paid", "paid_claim"], f"claims 2000-2024{' residential' if res else ' all occupancy'}",
                          t20, x10, x00)
        po = policies_frame(res)
        ps, s2 = allocate(po, ["policies"], f"policies in force 2024-07-01{' residential' if res else ' all occupancy'}",
                          t20, x10, x00)
        summaries += [s1, s2]
        d = pd.DataFrame(index=out.index)
        d["paid"] = cs["paid"].reindex(out.index).fillna(0.0)
        d["n_paid_claims"] = cs["paid_claim"].reindex(out.index).fillna(0.0)
        d["policies"] = ps["policies"].reindex(out.index).fillna(0.0)
        okhu = out["housing_units"] > 0
        for num, name in [("paid", "paid_per_hu"), ("n_paid_claims", "claims_per_hu"), ("policies", "policies_per_hu")]:
            out[name + sfx] = (d[num] / out["housing_units"]).where(okhu)
            if res:
                out[num.replace("n_paid_claims", "paid_claims") + "_total"] = d[num]
        if res:
            n_out = len(cl) - cl["censusGeoid"].notna().sum()
            print(f"residential claims 2000-2024: {len(cl):,} records, ${cl['paid'].sum():,.0f} net paid; "
                  f"in NRI tracts after allocation: ${d['paid'].sum():,.0f}")
            print(f"residential policies in force 2024-07-01: {len(po):,} records, {po['policies'].sum():,.0f} policies; "
                  f"in NRI tracts: {d['policies'].sum():,.0f}")
    for m in ["paid_per_hu", "claims_per_hu", "policies_per_hu"]:
        out["grp_" + m] = groups(out[m])
        out["z_" + m] = np.log1p(out[m])
        out["z_" + m] = (out["z_" + m] - out["z_" + m].mean()) / out["z_" + m].std(ddof=0)
    for m, col in MEASURE_COL.items():
        out["nri_" + m] = t[col]
        out["nri_grp_" + m] = t["grp_" + m]
    out.index.name = "tract_fips"
    out.to_csv(TABLES / "nfip_tract_measures.csv")
    summ = pd.concat(summaries, ignore_index=True)
    summ.to_csv(TABLES / "nfip_crosswalk_summary.csv", index=False)
    print(summ.round(4).to_string())

    # ---- agreement with NRI (gate)
    rows = []
    for v in ["paid_per_hu", "claims_per_hu", "policies_per_hu",
              "paid_per_hu_allocc", "claims_per_hu_allocc", "policies_per_hu_allocc"]:
        for m in MEASURE_COL:
            ok = out[v].notna()
            rho = out.loc[ok, v].rank().corr(out.loc[ok, "nri_" + m].rank())
            rows.append(dict(nfip_measure=v, nri_measure=m, spearman=rho, n_tracts=int(ok.sum()),
                             residential_only=not v.endswith("_allocc"), caveat=CAVEAT))
    cor = pd.DataFrame(rows)
    cor.to_csv(TABLES / "nfip_nri_correlations.csv", index=False)
    print(cor.drop(columns="caveat").round(3).to_string())
    any_rows = []
    for m in MEASURE_COL:
        g = out.groupby("nri_grp_" + m)
        any_rows.append(pd.DataFrame({"nri_measure": m, "n_tracts": g.size(),
                                      "share_any_paid_claim": g["paid_total"].apply(lambda s: (s > 0).mean()),
                                      "mean_paid_per_hu": g["paid_per_hu"].mean(),
                                      "median_policies_per_hu": g["policies_per_hu"].median(),
                                      "mean_policies_per_hu": g["policies_per_hu"].mean()}).rename_axis("nri_group").reset_index())
    anyc = pd.concat(any_rows, ignore_index=True)
    anyc.to_csv(TABLES / "nfip_any_claim_by_nri_group.csv", index=False)
    print(anyc.round(4).to_string())
    print("groups:", {m: out["grp_" + m].value_counts().to_dict() for m in ["paid_per_hu", "claims_per_hu", "policies_per_hu"]})
    gate = cor[(cor.nri_measure == "combined") & cor.nfip_measure.isin(["paid_per_hu", "claims_per_hu"])]
    print("GATE (positive Spearman with combined NRI):", "PASS" if (gate.spearman > 0).all() else "FAIL")


if __name__ == "__main__":
    main()
