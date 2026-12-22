# 4. Results

<!-- Number sourcing: every number below is followed by an HTML comment naming the output/ file it comes from. Effects are average marginal effects in percentage points (extra denials per 100 applications), with 95% confidence intervals from standard errors clustered by census tract, unless stated otherwise. -->

The results come in five parts:

1. **Overall denial rates.** Flood risk is not associated with them in any reliable way (Section 4.1).
2. **Denial reasons.** There is one exception to the null pattern: applications in coastal-risk tracts are denied for *collateral* more often than comparable applications elsewhere (Section 4.2).
3. **Post-hoc checks.** These show that this collateral gap tracks coastal neighborhoods, not coastal flood hazard (Section 4.3).
4. **NFIP claims.** Replacing the modeled hazard with realized flood-insurance claims does not change the conclusion (Section 4.4).
5. **Extensions.** Loan pricing and the 2023 storms show nothing. Florida differs from California: there, coastal denials rise with coastal risk (Section 4.5).

## 4.1 Flood risk and the probability of denial

Raw denial rates barely differ across flood-risk groups (Figure 1).
- **Inland:** 9.3% of applications are denied in the lowest quintile and 9.0% in the highest. <!-- output/tables/denial_rate_by_flood_group.csv -->
- **Coastal:** the rate is 9.1% in tracts with no coastal risk <!-- output/tables/denial_rate_by_flood_group.csv --> and 7.8% to 10.1% across the five coastal-risk groups, <!-- output/tables/denial_rate_by_flood_group.csv --> with no ordering by hazard.

Table 5 follows the headline contrast up the specification ladder.

**Table 5. Highest vs reference flood-risk group: effect on P(denied), logit AME (pp), missing-data treatment (a)** <!-- output/tables/denial_models.csv -->

| Spec | Inland Q5 vs Q1 | Combined Q5 vs Q1 | Coastal Q5 vs None |
|---|---|---|---|
| 1 Flood risk only | −0.31 [−0.84, +0.21] | −0.38 [−0.90, +0.14] | −0.60 [−1.86, +0.67] |
| 2 + applicant and loan | −0.45 [−0.87, −0.02] | −0.49 [−0.91, −0.07] | +0.03 [−1.21, +1.26] |
| 3 + CLTV, property value | −0.37 [−0.78, +0.05] | −0.41 [−0.82, +0.01] | +0.38 [−0.88, +1.65] |
| 4 + tract income, population | −0.28 [−0.70, +0.13] | −0.32 [−0.73, +0.09] | +0.42 [−0.85, +1.69] |
| 5 + county FE | −0.42 [−0.89, +0.05] | −0.46 [−0.93, +0.01] | +1.03 [−0.34, +2.40] |
| 6 + lender FE (primary) | **−0.31 [−0.75, +0.14]** | **−0.33 [−0.77, +0.12]** | **+0.81 [−0.42, +2.05]** |
| N, spec 6 | 235,809 | 235,809 | 235,809 |

**Inland and combined.** Inland and combined flooding behave almost identically, because inland risk dominates the combined measure.
- Point estimates are small and slightly negative at every step.
- At the primary specification, the highest-risk quintile is 0.31 points *less* likely to be denied than the lowest, <!-- output/tables/denial_models.csv --> a difference that cannot be distinguished from zero.
- The only intervals that exclude zero are at spec 2, and they disappear once property and tract characteristics enter.

**Coastal.** Coastal estimates move from negative to positive as controls are added. This is the pattern expected if coastal applicants' higher incomes (Section 2.6) mask a disadvantage. The intervals are wide, however: only 2,698 applications fall in the top coastal group. <!-- output/tables/denial_rate_by_flood_group.csv --> Every coastal estimate in Table 5 includes zero. Within coastal-risk tracts, the top group is no different from the bottom: −0.41 [−2.19, +1.37] at spec 6. <!-- output/tables/denial_models.csv -->

**Robustness.** The conclusion does not depend on how missing data are handled, on the functional form, or on how flood risk is entered. At spec 6:
- *Missing-data treatments:* the inland estimate is −0.31 under (a), −0.42 under (b) and −0.29 under (c). <!-- output/tables/denial_models.csv -->
- *Linear probability model:* −0.32. <!-- output/tables/denial_models.csv -->
- *Continuous rate:* a one-standard-deviation increase in inland risk changes the denial probability by −0.09 points [−0.23, +0.05]. <!-- output/tables/denial_models.csv --> For coastal risk the change is +0.05 [−0.09, +0.18]. <!-- output/tables/denial_models.csv -->

The complete results for all three measures, both functional forms, all three missing-data treatments and both estimators are in `output/tables/denial_models_formatted.md`.

## 4.2 Why applications are denied

**Composition.** Among denied applications, the share citing collateral is flat across inland groups: 20.2% in the lowest quintile and 18.8% in the highest. <!-- output/tables/denial_reasons_by_flood_group.csv --> Across coastal groups it nearly doubles, from 18.3% in tracts with no coastal risk to 34.3% in the top group (Figure 2). <!-- output/tables/denial_reasons_by_flood_group.csv --> As Section 3.6 explains, a share can rise simply because other reasons fall. The question is whether collateral denials themselves become more common.

**Rate framing.** They do, in coastal tracts.
- **Raw rates:** 1.67 of every 100 applications in tracts with no coastal risk are denied for collateral, compared with 2.93 in the top coastal group (Figure 4). <!-- output/tables/denial_reason_group_rates.csv -->
- **Adjusted:** Table 6 shows that this gap survives applicant income, loan size, tract income, county fixed effects and lender fixed effects. It does not shrink when applicant income enters: +1.26 at spec 1 and +1.61 at spec 2. <!-- output/tables/denial_reason_models.csv -->
- **Other reasons do not follow the property story:**
  - insufficient cash does not rise;
  - the initial drop in credit-history denials (−0.37 [−0.62, −0.12]) loses significance once applicant income is controlled; <!-- output/tables/denial_reason_models.csv --> coastal buyers earn more, which explains it;
  - DTI shows no pattern.

**Table 6. Denial for a given reason, highest flood group vs reference, logit AME (pp), rate framing** <!-- output/tables/denial_reason_models.csv -->

| | Spec 1 | Spec 2 (+ income, loan) | Spec 3 (+ tract income, county FE, lender FE) |
|---|---|---|---|
| **Coastal, Q5 vs None** | | | |
| Collateral | +1.26 [+0.42, +2.10] | +1.61 [+0.68, +2.53] | **+1.60 [+0.61, +2.58]** |
| Insufficient cash | −0.33 [−0.68, +0.02] | −0.32 [−0.68, +0.04] | −0.16 [−0.68, +0.36] |
| Credit history | −0.37 [−0.62, −0.12] | −0.24 [−0.55, +0.07] | −0.17 [−0.58, +0.24] |
| DTI | −0.43 [−1.17, +0.31] | −0.20 [−0.97, +0.56] | −0.08 [−1.01, +0.85] |
| **Inland, Q5 vs Q1** | | | |
| Collateral | −0.19 [−0.46, +0.09] | −0.12 [−0.39, +0.15] | −0.31 [−0.62, +0.01] |
| Insufficient cash | −0.18 [−0.32, −0.03] | −0.19 [−0.34, −0.04] | −0.09 [−0.29, +0.10] |
| Credit history | +0.04 [−0.10, +0.18] | +0.10 [−0.04, +0.23] | −0.03 [−0.19, +0.13] |
| DTI | +0.17 [−0.18, +0.52] | −0.05 [−0.39, +0.29] | +0.02 [−0.28, +0.33] |

Collateral denials in the top coastal group, spec 3: 79 of 218 denials. <!-- output/tables/denial_reason_models.csv --> N at spec 3: 211,538 (collateral), 198,683 (insufficient cash), 209,177 (credit history), 229,774 (DTI). <!-- output/tables/denial_reason_models.csv -->

**Pre-specified tests.** The pre-specified test is the contrast (collateral + insufficient cash) − (credit history + DTI) at spec 3, one per flood measure, at a Bonferroni threshold of p < 0.0167. <!-- output/tables/denial_reason_contrast.csv -->

| Measure | Contrast | 95% CI | p |
|---|---|---|---|
| Inland | −0.39 | [−0.87, +0.09] | 0.110 |
| Combined | −0.41 | [−0.88, +0.07] | 0.095 |
| Coastal | **+1.68** | **[+0.32, +3.05]** | **0.016** |

<!-- all three rows: output/tables/denial_reason_contrast.csv -->

- **Inland and combined:** the contrasts are negative and not significant. Inland flood risk does not shift denials toward the property.
- **Coastal:** the contrast passes the threshold, but only narrowly, and it rests almost entirely on collateral. The same contrast from the linear probability model is +1.06 [−0.12, +2.24], p = 0.079. <!-- output/tables/denial_reason_contrast.csv -->

**No dose-response.** If coastal flood hazard drove collateral denials, the gap should grow with the hazard. It does not. At spec 3, the effect relative to tracts with no coastal risk is:

| Coastal group | Q1 | Q2 | Q3 | Q4 | Q5 |
|---|---|---|---|---|---|
| Effect (pp) | +0.74 | +0.22 | +0.19 | +0.76 | +1.60 |

<!-- all five cells: output/tables/denial_reason_models.csv -->

The top coastal group is not distinguishable from the bottom one: +0.86 [−0.42, +2.14]. <!-- output/tables/denial_reason_models.csv -->

**Share framing.** The descriptive share framing tells the same story more weakly. The collateral share in the top coastal group falls from +16.1 points at spec 1 to +8.1 [+2.1, +14.2] at spec 3. <!-- output/tables/denial_reason_models.csv -->

## 4.3 Is the coastal collateral gap about flooding? Post-hoc checks

The following checks were added after the pre-specified results were seen. They are diagnostics, not tests. Each adds controls to the spec 3 collateral model in the rate framing.

**House price and loan-to-value.** Coastal-risk tracts are expensive:
- the median property value is $1.0–1.2 million in the coastal groups, against $695,000 in tracts with no coastal risk; <!-- output/tables/collateral_price_check_context.csv -->
- median combined loan-to-value is 80 or just below in every group. <!-- output/tables/collateral_price_check_context.csv -->

**Housing age.** Coastal-risk tracts also have older housing: 38–45% of homes were built in 1980 or later, against 53% in tracts with no coastal risk. <!-- output/tables/collateral_age_check_context.csv -->

**Table 7. Coastal collateral denials, Q5 vs None, logit AME (pp), rate framing** <!-- output/tables/collateral_price_check.csv; output/tables/collateral_age_check.csv -->

| Model | Estimate | N |
|---|---|---|
| Spec 3 (pre-specified) | +1.60 [+0.61, +2.58] | 211,538 |
| + house price, loan-to-value | +1.64 [+0.67, +2.60] | 211,538 |
| + housing age | +1.47 [+0.50, +2.44] | 211,536 |
| + house price, loan-to-value, housing age | +1.52 [+0.56, +2.48] | 211,536 |

<!-- rows 1-2: output/tables/collateral_price_check.csv; rows 3-4: output/tables/collateral_age_check.csv -->

**The gap survives every control.**
- *Price and loan-to-value:* adding them leaves it essentially unchanged.
- *Housing age:* it shrinks only slightly, and age pushes the wrong way to explain it. Within a county, tracts with a larger share of pre-1960 homes have *fewer* collateral denials: −0.13 per 10-point increase in that share [−0.17, −0.09], from the linear probability model. <!-- output/tables/collateral_age_check.csv -->

**But the gap does not follow flood hazard.** With price, loan-to-value and housing age all controlled:
- the *lowest* coastal-risk group, where expected flood losses are smallest, shows a gap of its own: +0.98 [+0.06, +1.91]; <!-- output/tables/collateral_age_check.csv -->
- the top group is not distinguishable from it: +0.54 [−0.76, +1.83]. <!-- output/tables/collateral_age_check.csv -->

The same pattern appears with price and loan-to-value alone: +1.01 [+0.07, +1.95] for the lowest group, <!-- output/tables/collateral_price_check.csv --> and +0.63 [−0.69, +1.94] for top vs bottom. <!-- output/tables/collateral_price_check.csv -->

**What this establishes.** Taken together, these results establish a **coastal-neighborhood collateral gap, not a flood-risk collateral gap**.

- Applicants in tracts that FEMA classifies as exposed to coastal flooding are denied for collateral more often than applicants elsewhere with the same income, loan size, house price, loan-to-value, housing age, county and lender.
- The data do not support coastal flood hazard as the reason: the gap is as large where the hazard is small as where it is large.
- Explanations that public HMDA cannot test include:
  - property types that are common near the coast and harder to appraise, such as condominiums and non-standard homes (HMDA identifies only "site-built, 1–4 units");
  - coastal permitting and zoning constraints.

## 4.4 Realized flood claims (NFIP)

**How claims relate to the NRI hazard.** Tract measures built from NFIP claims agree with the NRI hazard in direction but only weakly. The rank correlation between claim dollars per housing unit and the combined NRI loss rate is 0.06; <!-- output/tables/nfip_nri_correlations.csv --> with the coastal rate it is 0.18. <!-- output/tables/nfip_nri_correlations.csv --> Average claim dollars per housing unit rise across inland NRI quintiles, from $12.7 to $48.7. <!-- output/tables/nfip_any_claim_by_nri_group.csv -->

**Claims in place of the NRI hazard.** Re-estimating the primary specification with claims in place of the NRI hazard gives the following results.
- **Headline:** applications in the top claim-dollar group are +0.65 points [+0.03, +1.27] more likely to be denied than those in tracts with no paid claims. <!-- output/tables/nfip_robustness_models.csv -->
- **Why little weight is warranted:**
  - without controls the same comparison is +0.04 [−0.71, +0.80]; <!-- output/tables/nfip_robustness_models.csv -->
  - the estimate does not rise steadily across groups;
  - claim counts give +0.45 [−0.21, +1.12]; <!-- output/tables/nfip_robustness_models.csv -->
  - in continuous form, claim dollars and claim counts point in opposite directions: +0.14 [+0.01, +0.27] and −0.08 [−0.15, −0.02] per standard deviation. <!-- output/tables/nfip_robustness_models.csv -->

**Flood-insurance take-up.** Adding take-up barely moves the NRI estimates:
- inland −0.37 [−0.82, +0.08], against −0.31 without it; <!-- output/tables/nfip_robustness_models.csv -->
- coastal +0.65 [−0.59, +1.88], against +0.81. <!-- output/tables/nfip_robustness_models.csv -->

Take-up itself has at most a borderline association with denial. <!-- output/tables/nfip_robustness_models.csv -->

**Caveat.** Because claims are filed only where policies exist, claims per housing unit reflect insurance coverage as well as flooding. The NFIP check confirms that the null result for flood risk is not an artifact of using a modeled hazard, but it is not a sharper measure of hazard.

## 4.5 Extensions: pricing, Florida, and the 2023 storms

These three extensions were specified before they were run (Section 3.9). Only headline results are reported. All estimates are in the corresponding output tables.

### Loan pricing

Lenders do not appear to charge more in flood-risk tracts instead of denying.
- **Sample:** 211,527 originated California loans report a numeric rate spread, out of 213,809 originated loans. 1,616 report "NA" and 666 "Exempt". <!-- output/tables/ext_pricing_sample.csv -->
- **Typical spread:** the mean is 15.6 basis points and the median 12.2. <!-- output/tables/ext_pricing_sample.csv -->
- **With full controls** (including loan-to-value and debt-to-income, plus county and lender fixed effects):
  - inland, top vs bottom quintile: −0.23 basis points [−1.85, +1.40]; <!-- output/tables/ext_pricing_models.csv -->
  - coastal, top group vs no coastal risk: −0.24 [−2.26, +1.78]. <!-- output/tables/ext_pricing_models.csv -->
- **Without controls:** the same contrasts are +0.92 [−2.99, +4.83] and −5.60 [−11.34, +0.14]. <!-- output/tables/ext_pricing_models.csv -->
- **Intermediate groups:** two intermediate coastal groups are priced lower than tracts with no coastal risk: Q1 −3.05 [−5.63, −0.48] and Q3 −3.28 [−5.29, −1.27]. <!-- output/tables/ext_pricing_models.csv --> They do not form an ordered pattern.
- **Caveat:** only approved loans are priced, so this comparison is conditional on approval.

### Florida

Florida's coastal results differ from California's.
- **Data:** 277,507 of 277,918 Florida applications (99.9%) match an NRI tract, <!-- output/tables/ext_florida_match.csv --> and 2,701 of Florida's 5,114 tracts carry positive coastal risk. California has 685 of 9,106.
- **Coastal risk, overall denial:** denial rises with coastal risk.
  - The top coastal group is denied +3.99 points [+3.22, +4.75] more often than tracts with no coastal risk. <!-- output/tables/ext_florida_models.csv -->
  - The lowest coastal group is not different from no-risk tracts (+0.26 [−0.28, +0.80]). <!-- output/tables/ext_florida_models.csv -->
  - Q2 and Q3 are flat, and Q4 is +1.76 [+1.04, +2.48]. <!-- output/tables/ext_florida_models.csv -->
- **Coastal risk, collateral denials:** these follow the same pattern.
  - Top group: +2.79 [+2.25, +3.32]. Lowest group: +0.32 [−0.02, +0.66]. <!-- output/tables/ext_florida_models.csv -->
  - Top vs lowest coastal group: +2.47 [+1.89, +3.05]. <!-- output/tables/ext_florida_models.csv -->
  - This is the dose-response pattern that California lacks (Section 4.3).
- **Coastal risk, other reasons:** the rise is not confined to property-side reasons.
  - Debt-to-income denials, a borrower-side reason, are also higher in the top coastal group: +1.52 [+0.94, +2.09]. <!-- output/tables/ext_florida_models.csv -->
  - Insufficient-cash denials: +0.33 [+0.07, +0.59] (p = 0.014, below the 0.0167 threshold). <!-- output/tables/ext_florida_models.csv -->
  - Credit-history denials: +0.12 [−0.12, +0.36], from the linear probability model. <!-- output/tables/ext_florida_models.csv --> The logit did not meet the convergence rule for this outcome (deviation 3 in the pre-specification).
- **Inland risk:** the pattern is the reverse of a hazard gradient.
  - The lowest inland quintile is denied more than every other group: 16.0% raw, against 12.7%–13.4% for the others. <!-- output/tables/ext_florida_groups.csv -->
  - With controls, Q5 vs Q1 is −2.98 [−3.67, −2.28]. <!-- output/tables/ext_florida_models.csv --> Q2 to Q5 are all 2.5–3.0 points below Q1, with no gradient among them. <!-- output/tables/ext_florida_models.csv -->
  - This points to something particular about Florida's lowest-inland-risk tracts, not to flood risk lowering denials.
- **How to read this:** these are cross-sectional associations under the same design as California, with the same limits (Section 3.8). The Florida coastal gradient is consistent with lenders responding to coastal flood risk. It is also consistent with anything else that rises with coastal exposure in Florida, such as insurance costs or property types. Public HMDA cannot separate the two.

### The 2023 California winter storms

Denials did not rise after the storms in the counties FEMA designated for household assistance, relative to other counties. Sample: 799,696 applications, 2022–2024, in 58 counties. <!-- output/tables/ext_storms_models.csv -->
- **Raw denial rates, 2022 / 2023 / 2024:** <!-- output/tables/ext_storms_rates.csv -->
  - designated counties: 8.6% / 9.2% / 8.4%;
  - other counties: 9.4% / 9.9% / 9.6%.
- **Estimates, with county and year fixed effects:**
  - designated × 2023: +0.07 points [−0.32, +0.46]; <!-- output/tables/ext_storms_models.csv -->
  - designated × 2024: −0.36 [−0.94, +0.23]; <!-- output/tables/ext_storms_models.csv -->
  - with applicant controls, 2024: −0.38 [−0.99, +0.24]. <!-- output/tables/ext_storms_models.csv -->
- **Collateral denials:** no change either; 2024: −0.15 [−0.44, +0.13]. <!-- output/tables/ext_storms_models.csv -->
- **Secondary comparison (any designation):** overall denials rise in 2024, +0.81 [+0.46, +1.16]. Collateral denials do not: +0.08 [−0.28, +0.43]. <!-- output/tables/ext_storms_models.csv -->
  - This comparison has only 4 untreated counties: Lassen, Orange, Riverside and Yuba. <!-- output/tables/ext_storms_counties.csv -->
  - Clustered standard errors are unreliable with so few comparison counties, so this result is not interpreted.
- **Limits:** HMDA has no application dates, and year-level timing is coarse. Designation reflects damage, administration and politics, not rainfall alone.
