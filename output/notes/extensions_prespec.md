# Pre-specification: three extensions (written 2026-12-21, before any results)

Decisions confirmed by the author on 2026-12-21: storm timing by year comparison;
Florida only; Florida headline models only; pricing with LTV and DTI controls.
No extension adds post-hoc checks. Anything changed after seeing results goes in the
deviations log at the bottom.

Sample rules for every new HMDA file are the California 2024 rules (completed
application, home purchase, first lien, principal residence, site-built, 1-4 units).
The download script applies them while streaming (disk space); applied to the
existing CA 2024 file they reproduce the Week 1 waterfall exactly (244,346 rows).

## E1. Loan pricing (California 2024)

- Sample: the 243,952 NRI-matched applications, restricted to originated loans
  (action_taken = 1) with a numeric `rate_spread`. Loans with "NA" or "Exempt" are
  excluded and counted. No trimming.
- Outcome: `rate_spread` (APR minus the average prime offer rate, percentage points),
  reported in **basis points**.
- Model: linear regression (OLS). Two specifications:
  - P1: flood groups only.
  - P2: flood groups + the full denial-model controls (log income, log loan amount,
    loan type, DTI category, CLTV bins, log property value, log tract income, log tract
    population, missing-value indicators) + county FE + lender FE. This is denial
    spec 6, treatment (a), so LTV and DTI are controlled.
- Flood measures: inland, coastal, combined, quintile groups as in the main paper.
- Headline terms: inland Q5 vs Q1; coastal Q5 vs None. All group terms reported.
- SEs clustered by census tract (CR1).
- Caveat to state: only approved loans are priced, so this is conditional on approval.

## E2. Florida 2024

- Same sample rules; join to FEMA NRI v1.20 Florida tracts; tract income and population
  from the same ACS 2023 5-year files used for California.
- Flood groups recomputed **within Florida** with the same rule (inland and combined:
  tract quintiles; coastal: None + quintiles of tracts with positive coastal risk).
- Models (headline only):
  - Denial: logit + LPM, denial spec 6 (full controls, county + lender FE),
    missing-data treatment (a).
  - Reasons: rate framing (denied for reason r, all applications), reason spec 3
    (log income, log loan amount, log tract income, county + lender FE), for
    collateral, insufficient cash, credit history, DTI. Logit AME + LPM.
- Flood measures: inland, coastal, combined. Headline terms as in E1.
- Not run for Florida: the specification ladder, missing-data treatments (b)/(c),
  the property-minus-borrower contrast, post-hoc checks, NFIP.
- SEs clustered by census tract (CR1). Bonferroni threshold for the reason models is
  0.05/3 = 0.0167, as in the main paper.
- Match-rate gate: stop if under 95% of applications match an NRI tract.

## E3. 2023 California winter storms (year comparison)

- Data: California HMDA 2022, 2023, 2024, same sample rules. County from `county_code`.
- Treated counties (primary): counties designated for FEMA Individuals and Households
  assistance (`ihProgramDeclared`) under DR-4683 (incident 2022-12-27 to 2023-01-31)
  or DR-4699 (incident 2023-02-21 to 2023-07-10). Public Assistance was declared for
  nearly every county, so it cannot separate affected from unaffected counties.
- Secondary: counties with any designation under either disaster.
- 2022 = before. 2023 and 2024 = after (separate terms).
- Outcomes: denied (primary); denied for collateral (secondary).
- Model: LPM, y = treated x 2023 + treated x 2024 + county FE + year FE.
  Two specifications: S1 as written; S2 adds log income (with missing flags),
  log loan amount, loan type.
- SEs clustered by **county**, since treatment is assigned by county. Number of
  counties is reported.
- Caveats to state: HMDA has only the application year; 2022 includes the last days of
  December 2022 after DR-4683 began; designation reflects damage and politics, not only
  rainfall.

## Deviations log

1. (E3, after the first run) The descriptive rates table `ext_storms_rates.csv` was
   extended to show the secondary treatment groups as well, so every reported cell has
   its N and event counts. No model or definition changed; estimates are identical.
2. (E3) Only 4 of 58 counties had no designation at all (Lassen 06035, Orange 06059,
   Riverside 06065, Yuba 06115), so the secondary "any designation" comparison has 4
   control clusters. Clustered standard errors are unreliable with so few control
   clusters; the secondary result is reported with this caveat and not interpreted.
3. (E2) Two Florida logits did not meet the estimator's convergence rule: credit-history
   denials, coastal and combined measures. The mean score was ~3e-13 (the likelihood is at
   its maximum) and no coefficient diverged (largest |b| about 4), but the strict final-step
   criterion was not reached even at 1,000 iterations. The rule was not loosened. For those
   two cells the paper reports the linear probability model instead; the logit rows stay in
   `ext_florida_models.csv` marked `converged = False`.
