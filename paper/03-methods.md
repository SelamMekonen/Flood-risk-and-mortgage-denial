# 3. Methods

<!-- Number sourcing: every number below is followed by an HTML comment naming the output/ file it comes from. Code: src/common/week2_common.py, src/2_descriptives/fe_diagnostic.py, src/2_descriptives/flood_variance.py, src/3_models/denial_models.py, src/3_models/reason_models.py, src/4_robustness/collateral_price_check.py, src/4_robustness/collateral_age_check.py, src/1_data/download_nfip.py, src/4_robustness/nfip_measures.py, src/4_robustness/nfip_models.py. Pre-specifications: output/notes/reason_prespec.md, output/notes/nfip_prespec.md. -->

The analysis asks two questions:

1. Are applications in tracts with higher flood risk denied more often, after accounting for observable differences in applicants, loans, neighborhoods, local markets and lenders?
2. When they are denied, do the reasons lenders give point to the property (collateral, insufficient cash) rather than the borrower (credit history, debt-to-income)?

This section describes the models used for each question, the choices that shape what they can identify, and a robustness check that replaces the modeled NRI hazard with realized flood-insurance claims.

## 3.1 Estimating equation

For application *i*, in tract *t*, county *c*, submitted to lender *l*, the main model is a logit:

> Pr(denied_i = 1) = Λ( α + Σ_k β_k · 1[G_t = k] + X_i′γ + W_t′δ + μ_c + λ_l )

- **Λ** is the logistic function.
- **G_t** is the flood-risk group of the application's tract, defined over tracts as in Section 2.5. The reference group is the lowest quintile for inland and combined flooding, and the "None" group for coastal flooding. For coastal flooding, the top-versus-bottom contrast within coastal-risk tracts (Q5 vs Q1) is also reported.
- **X_i** contains applicant and loan characteristics.
- **W_t** contains tract characteristics from the ACS.
- **μ_c** and **λ_l** are county and lender fixed effects.

Flood risk enters in two ways:

- as group dummies (primary, so that estimates line up with the descriptive tables);
- as the continuous loss rate, standardized over the 9,106 NRI tracts, so that a one-unit change is one tract-level standard deviation. <!-- output/tables/flood_group_bin_edges.csv -->

Continuous controls enter in logs: applicant income, loan amount, property value, tract median household income and tract population. Combined loan-to-value enters in bins (≤60, 60–80, 80–90, 90–95, 95–100, >100, reference 60–80), because HMDA contains implausible extreme values. DTI enters as the ordered categories described in Section 2.4, as dummies. Loan type enters as dummies. These functional forms were fixed before any model was estimated.

Logit coefficients are not reported. All effects are **average marginal effects (AMEs) in percentage points**:
- for a group dummy, the change in the average predicted denial probability when every application is moved from the reference group to that group, holding everything else at its observed value;
- for the continuous measure, the average derivative times one standard deviation.

Standard errors for AMEs use the delta method with the clustered covariance described in Section 3.3. As a check on functional form, every logit is re-estimated as a linear probability model (LPM) with the same regressors and fixed effects. In the main specification ladder, the LPM uses the logit's estimation sample, so the two differ only in functional form.

## 3.2 What county and lender fixed effects do and do not identify

Flood risk is measured at the tract, so tract fixed effects would absorb it entirely and are not used. County fixed effects absorb everything that differs between counties: housing markets, price levels, local regulation, and the average flood hazard of the county itself. With county fixed effects, the flood coefficients are identified only from differences between tracts **within the same county**.

Before estimating any model, I measured how much of the flood variation survives this. Regressing each tract-level loss rate on county dummies across the 9,106 tracts gives:

- **Inland:** R² = 0.210, <!-- output/tables/fe_diagnostic_r2.csv --> so 79% of the variation lies within counties. <!-- output/tables/fe_diagnostic_r2.csv -->
- **Coastal:** R² = 0.050. <!-- output/tables/fe_diagnostic_r2.csv -->
- **Combined:** R² = 0.207. <!-- output/tables/flood_variance_decomposition.csv -->
- **Weighted by applications** instead of tracts, the inland R² is 0.264. <!-- output/tables/fe_diagnostic_r2.csv -->

County fixed effects therefore leave most of the identifying variation in place. That variation is concentrated, however:

- Los Angeles County alone accounts for 40.9% of the within-county variation in inland risk; <!-- output/tables/fe_diagnostic_by_county.csv --> Riverside adds 11.4% <!-- output/tables/fe_diagnostic_by_county.csv --> and San Bernardino 10.2%. <!-- output/tables/fe_diagnostic_by_county.csv -->
- For coastal risk, 38 of the 58 counties contain only "None" tracts, <!-- output/tables/fe_diagnostic_by_county.csv --> so within-county coastal comparisons come from the remaining 20 counties. <!-- output/tables/flood_variance_decomposition.csv -->

Lender fixed effects compare applicants who applied to the same lender. They absorb differences in underwriting standards, product mix and reporting practices across institutions, including differences in how lenders choose and record denial reasons. A logit cannot estimate a fixed effect for a lender that never (or always) denies in the sample. Those lenders are dropped, iteratively with the county fixed effects. In the main ladder this removes 312 lenders and reduces the sample from 243,952 to 235,809 applications. <!-- output/tables/denial_models.csv -->

Neither set of fixed effects addresses **sorting within a county**. If applicants who are riskier on unobserved dimensions (above all, credit score) buy in flood-exposed tracts within the same county, or apply to different lenders for that reason, the flood coefficients absorb that difference. The fixed effects narrow the comparison; they do not make flood risk as good as randomly assigned.

## 3.3 Standard errors

The regressor of interest is a tract-level variable shared by every application in the tract. Errors are also likely correlated within tracts, through shared appraisers, local market conditions and unobserved neighborhood traits. Conventional standard errors would treat each application as independent information about flood risk and would be far too small.

All standard errors are therefore **clustered by census tract**, using the CR1 small-sample correction G/(G−1) · (N−1)/(N−K). <!-- output/tables/denial_models.csv --> This is the correction applied by Stata and statsmodels. The full sample has 8,834 tract clusters, <!-- output/tables/denial_models.csv --> 8,829 after lenders without outcome variation are dropped, <!-- output/tables/denial_models.csv --> which is enough for cluster-robust inference to be reliable.

The estimator was written for this project, because the available fixed-effects packages do not run in the project's Python version. It is a sparse Newton–Raphson logit with fixed effects entered as dummies. On a random subsample of 39,885 applications with county fixed effects, its coefficients and clustered standard errors match statsmodels to within 4 × 10⁻¹³ and a relative 4 × 10⁻¹¹ respectively. Its AMEs match direct computation from predicted probabilities. <!-- output/denial_models_log.txt --> All 612 rows of the main ladder come from converged models. <!-- output/tables/denial_models.csv -->

## 3.4 The specification ladder

Controls are added in stages, so that the flood coefficient can be watched as each block of potential confounders enters:

**Table 4. Specification ladder for P(denied)** <!-- output/tables/denial_models.csv -->

| Spec | Adds | N, treatment (a) |
|---|---|---:|
| 1 | Flood risk only | 243,952 |
| 2 | Log applicant income, log loan amount, loan type, DTI | 243,952 |
| 3 | CLTV bins, log property value | 243,952 |
| 4 | Log tract median household income, log tract population | 243,952 |
| 5 | County fixed effects | 243,952 |
| 6 | Lender fixed effects | 235,809 |

The ordering runs from what describes the applicant, to what describes the property, to what describes the neighborhood and market, to the lender. Two comparisons along the ladder are informative:

- **From spec 1 to specs 2–4:** whether the raw difference in denial rates reflects differences in who applies in flood-exposed tracts. This matters because coastal flood exposure in California overlaps with high-income, high-price neighborhoods (Section 2.6).
- **From spec 4 to specs 5–6:** whether the differences reflect where and with whom they apply.

Specification 6 with missing-data treatment (a) and flood groups is the primary specification. The headline estimate is the AME of moving from the lowest to the highest flood-risk group. Every specification is run for inland, coastal and combined flooding, with flood risk entered both as groups and as the continuous rate. The ladder was fixed before any model was run, and all of it is reported.

## 3.5 Missing data

Property value, combined loan-to-value and DTI are missing more often for denied applications than for others (Table 2), so how they enter the model is a substantive choice. Applicant income that is zero, negative or missing, and suppressed tract median income, raise the same issue. I do not choose a single treatment. All three are run side by side:

- **(a) Missing-indicator categories, all rows (primary).** Missing values of a continuous control are set to the sample median and flagged with an indicator. Missing CLTV and DTI become their own category.
- **(b) Without the property value, CLTV and DTI controls, all rows.** Income and tract-income gaps are still handled with indicators.
- **(c) Complete cases only.** This is one fixed sample across specs 1–6, of applications with property value, CLTV, DTI, positive income and tract income all present: 234,517 applications in specs 1–5 <!-- output/tables/denial_models.csv --> and 226,336 in spec 6. <!-- output/tables/denial_models.csv -->

Treatment (c) drops denied applications selectively (Table 2). Treatment (b) avoids the selection but omits controls that matter for underwriting. Agreement across the three is evidence that the missing-data choice does not drive the result; disagreement would itself be a finding. N is reported for every model.

## 3.6 Denial reasons: two framings

The reason analysis focuses on four reasons:

- two property-side reasons: collateral (HMDA code 4) and insufficient cash (code 5);
- two borrower-side reasons: credit history (code 3) and debt-to-income (code 1).

Code 8, "mortgage insurance denied", is excluded from the property side, because it refers to mortgage default insurance, not flood insurance (Section 2.4). The analysis was pre-specified in writing, before any reason model was estimated, in `output/notes/reason_prespec.md`. Two deviations, both forced by estimation problems and neither affecting the reported results, are logged in that file.

The reasons are analyzed under two framings, because the two answer different questions:

- **Rate framing (primary).** The outcome is "denied and the denial cites reason *r*", estimated over all applications. It asks whether applicants in flood-exposed tracts are more likely to be denied *for* a given reason. It does not condition on the outcome, so it has a clean interpretation as a probability per application.
- **Share framing (descriptive).** The outcome is "cites reason *r*", estimated over denied applications only. This is the composition shown in the descriptive tables. It conditions on being denied, so a shift in composition can arise purely because the set of denied applicants changes: if fewer borrower-side denials occur in a tract group, property-side reasons make up a larger share even if property-side denials do not rise. The share framing is reported for comparability with the descriptives, not as a test.

The reason models use a shorter, pre-specified ladder, chosen to test whether applicant income explains any shift in reasons:

- spec 1: flood group only;
- spec 2: adds log applicant income and log loan amount;
- spec 3: adds log tract income, county fixed effects and lender fixed effects.

DTI, loan-to-value and property value are left out of this ladder. DTI and loan-to-value are direct inputs to the DTI, collateral and cash reasons, so controlling for them would partly condition on the outcome.

Rare reasons make separation more common. In the rate framing, the lenders and counties dropped at spec 3 reduce N to between 198,683 and 229,774 depending on the reason. <!-- output/tables/denial_reason_models.csv --> The reason LPMs are run on the full sample.

The test of the property-versus-borrower question is a single contrast per flood measure:

> Δ = (AME_collateral + AME_insufficient cash) − (AME_credit history + AME_DTI)

- It is evaluated for the top versus reference flood group, in the rate framing, at spec 3.
- Its standard error combines the four models through their tract-clustered influence functions, so that correlation across the four outcomes is accounted for.
- With three flood measures there are three primary tests, so the pre-specified threshold is p < 0.05/3 ≈ 0.0167 (Bonferroni). <!-- output/tables/denial_reason_contrast.csv -->

Two further checks on the collateral reason were added **after** seeing the pre-specified results and are labeled post-hoc wherever they appear:
- adding house price and loan-to-value;
- adding the age of the tract's housing stock (ACS 2019–2023, table B25034).

They are reported in the main text, in their own subsection of the results, as diagnostics of a result, not as tests.

## 3.7 Robustness: realized flood claims (NFIP)

The NRI loss rates are modeled hazard estimates. As an independent check, I build tract measures from FEMA's public National Flood Insurance Program (NFIP) files. The plan, including a gate that had to pass before any model was run, was written in advance in `output/notes/nfip_prespec.md`.

**Geography.** The public claims and policies files carry a 12-character census block-group code, in a mix of census vintages, so the measures are built at the tract rather than the county or ZIP code. Codes that are valid 2020 tracts are used directly. Codes from 2010 (and, via 2010, 2000) are split across 2020 tracts by land-area share using the Census tract relationship files. After this step:
- 99.6% of net claim dollars are placed on a 2020 tract; <!-- output/tables/nfip_crosswalk_summary.csv -->
- 97.7% of policies carry a 2020 tract code directly and 2.0% are split over from 2010 tracts. <!-- output/tables/nfip_crosswalk_summary.csv -->

**Measures.** Three measures are built per tract, each divided by ACS housing units:
- net claim dollars paid, for residential losses in 2000–2024 (primary);
- the number of paid claims;
- residential policies in force on 1 July 2024 (take-up).

Most tracts had no paid residential claim over the 25 years: 6,928 of 9,106. <!-- output/tables/nfip_tract_measures.csv --> Each measure is therefore grouped like the coastal NRI measure: "None" plus quintiles of the positive tracts. Claim dollars are summed in nominal terms. The groups depend only on how tracts rank, so converting to constant dollars would mainly give older losses more weight relative to recent ones.

**Gate and models.**
- *Gate:* the claims measures had to be positively rank-correlated with the combined NRI rate. Both passed, though weakly. <!-- output/tables/nfip_nri_correlations.csv -->
- *Substitution:* the primary specification (spec 6, treatment (a)) is then re-estimated with the claims measures in place of NRI.
- *Take-up:* policy take-up is added as a separate set of groups, alongside each NRI measure and alongside claim dollars. A tract where few homeowners insure is a different lending environment from one where most do.

**Caveat.** NFIP claims exist only where NFIP policies exist, so claims per housing unit reflects insurance penetration as well as flood hazard. Tracts with frequent but uninsured flooding look safe on this measure. This is a check on the NRI measure, not a better version of it.

## 3.8 What the design cannot claim

The estimates are conditional associations, not causal effects of flood risk on lending.

- **Flood risk is not randomly assigned.** Flood-exposed tracts differ from others in housing stock, prices, amenities (most obviously coastal location) and the people who buy there. County and lender fixed effects remove differences between counties and between lenders, but not sorting across tracts within a county.
- **Tract-level measurement attenuates the estimates.** Flood risk varies sharply within tracts, and public HMDA has no property address (Section 2.6). Assigning every application its tract's average hazard is classical measurement error in the regressor of interest, which biases flood coefficients toward zero. A null result is therefore weaker evidence of no relationship than it would be with property-level hazard data. For the same reason, the design describes outcomes across neighborhoods, not lenders' treatment of a given flood-exposed property.
- **There is no credit score.** Credit history is a central underwriting input, and public HMDA does not report it. If credit quality differs systematically across flood-risk groups within a county, the denial models attribute that difference to flood risk. The reason analysis partly addresses this, since selection on credit should appear as credit-history denials, not collateral denials. That relies on lenders' reported reasons being accurate and complete.
- **Many models, few pre-specified tests.** The paper reports hundreds of estimates across measures, specifications, treatments and estimators. Only the specification ladder and the three reason contrasts were designated as primary in advance. Individually significant cells elsewhere, including in the post-hoc checks, should be read with that in mind.

## 3.9 Extensions: pricing, Florida, and the 2023 storms

Three extensions were specified in writing before they were run (`output/notes/extensions_prespec.md`). Each new HMDA file uses the California sample rules. Applied to the California 2024 file, those rules reproduce the Week 1 sample row for row (244,346 applications). <!-- output/tables/hmda_waterfall.csv; check logged in output/ext_download_log.txt -->

**Loan pricing (California 2024).** Lenders might charge more in flood-risk tracts instead of denying.
- *Sample:* originated loans with a reported rate spread, which is the loan's APR minus the average prime offer rate.
- *Model:* linear regression of the rate spread, in basis points, on the flood groups. It is run once without controls and once with the full primary control set (including loan-to-value and debt-to-income) plus county and lender fixed effects. Standard errors are clustered by tract.
- Only approved loans are priced, so these estimates are conditional on approval.

**Florida 2024.** Florida has far more coastal flood exposure than California.
- *Data:* the same sample rules, matched to the NRI's Florida tracts and the same ACS tables.
- *Flood groups:* recomputed within Florida using the same rule.
- *Models:* only the headline ones.
  - Denial: primary specification (spec 6, treatment (a)), logit and LPM.
  - Four reason rates: reason specification 3.
- Not run for Florida: the ladder, the other missing-data treatments, the property-minus-borrower contrast and the post-hoc checks.

**The 2023 California winter storms.** Public HMDA reports only the year of an application, so storm timing can be studied only by comparing years.
- *Data:* California applications from 2022 (before) and 2023 and 2024 (after).
- *Comparison:* counties FEMA designated for Individuals and Households assistance under the two storm disasters (DR-4683 and DR-4699; 25 of 58 counties) against all other counties. <!-- output/tables/ext_storms_counties.csv -->
  - FEMA declared Public Assistance, which funds public infrastructure, for almost every county. "Any designation" is therefore reported only as a secondary comparison; it leaves 4 counties untreated. <!-- output/tables/ext_storms_counties.csv -->
- *Model:* linear probability model with county and year fixed effects, with and without applicant controls. Standard errors are clustered by county, because the storms are assigned by county.
- *Outcomes:* denial, and denial for collateral.

## Open items

- [ ] **Independent check of `src/3_models/denial_models.py`.** It was written in a separate session. Its validation against statsmodels is logged (`output/denial_models_log.txt`), but its code has not been reviewed line by line.
- [x] **Full-pipeline reproduction.** On 2026-12-19, `run_all.sh` regenerated all 33 tables and 4 figures byte-for-byte identical to the previous outputs (run time about 14 minutes). On 2026-12-21, after the extensions were added and the scripts were reorganized into numbered folders under `src/`, a second full run (about 15 minutes) regenerated all 41 tables and 4 figures. All were byte-for-byte identical except `denial_models_formatted.md`, whose only change is the script path in its header comment.
- [ ] **Keys and Mulder (2020)** citation in Section 1 still needs checking against the original paper (the NBER site refused automated access).
