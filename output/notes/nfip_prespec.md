# NFIP robustness check: pre-specification

Written 2026-12-18, before any NFIP measure was correlated with NRI or entered in a model. This implements Step 4 of the Week 2 brief, using the decisions the user recorded on 2026-11-13: Census crosswalk; take-up snapshot on 2024-07-01.

## Geography

The public OpenFEMA files (`NfipClaims` v3, `NfipPolicies` v3) carry `censusGeoid`, a 12-character census **block group** code in mixed census vintages. There is no county-only or ZIP-only limitation, so the measures are built at the **2020 census tract**: the first 11 characters of `censusGeoid`, allocated to 2020 tracts as follows.

1. The code is a valid 2020 CA tract: use it as is.
2. Otherwise, if it is a valid 2010 tract: split across 2020 tracts by land-area share. Source: Census `tab20_tract20_tract10_st06.txt`; weight = AREALAND_PART / AREALAND_TRACT_10, falling back to total area for tracts with zero land.
3. Otherwise, if it is a valid 2000 tract: 2000 → 2010 by land-area share (Census `ca06trf.txt`, AREALANDPT / AREALAND00), then 2010 → 2020 as in step 2.
4. Otherwise, or if `censusGeoid` is missing: unallocated. Count and report.

A code valid in more than one vintage is taken at the most recent one. This cannot be checked and is a stated limitation.

## Measures (per 2020 tract)

- **Sample:** residential records only, occupancyType in {1, 2, 3, 11, 12, 13, 14, 15, 16}, because the denominator is housing units. All-occupancy versions appear only in the correlation table, as a sensitivity check.
- **Denominator:** housing units from ACS 2019–2023 B25001. Tracts with 0 or missing housing units get a missing measure.
- **Primary realized-loss measure, `paid_per_hu`:** net NFIP payments (building + contents + ICC; nominal $), losses dated 2000–2024, divided by housing units. This is the closest analogue to NRI's dollar loss rate.
- **Secondary, `claims_per_hu`:** number of claims with net payment > 0, losses 2000–2024, per housing unit.
- **Take-up, `policies_per_hu`:** sum of `policyCount` over residential policy terms in force on 2024-07-01, per housing unit. In force means effective ≤ 2024-07-01 < termination, and not cancelled on or before 2024-07-01.
- **Groups:** most tracts have no claims. Each measure is therefore grouped like the coastal NRI measure: "None" (zero) plus quintiles over the positive tracts (over the 9,106 NRI tracts). Reference group = "None"; Q5 vs Q1 is also reported.
- **Continuous form:** log(1 + measure), standardized over the 9,106 NRI tracts.

**Caveat, stated in every output:** claims exist only where policies exist. Claims per housing unit therefore reflects insurance penetration as well as hazard. It is a check on the NRI measure, not a better version of it.

## Step 1: agreement with NRI (the gate)

- Over the 9,106 NRI tracts, report the Spearman rank correlation of `paid_per_hu`, `claims_per_hu` and `policies_per_hu` with inland, coastal and combined NRI loss rates.
- Also report the share of tracts with any paid claim, by NRI group.
- **Gate:** if `paid_per_hu` or `claims_per_hu` is not positively correlated with the combined NRI rate, stop and report before running any model.

## Step 2: models (`output/tables/nfip_robustness_models.csv`)

All models use the Week 2 primary specification. That is spec 6 of `src/3_models/denial_models.py`: applicant controls, CLTV/property value, tract controls, county FE and lender FE, with missing-data treatment (a). Outcome `denied`. Logit AMEs in percentage points and the LPM on the same sample. SEs clustered by census tract (CR1). N and denials reported for every model.

| ID | Flood / NFIP terms | Forms |
|---|---|---|
| N1 | `paid_per_hu` groups in place of NRI | groups (primary); continuous |
| N2 | `claims_per_hu` groups in place of NRI | groups; continuous |
| N3 | `paid_per_hu` groups + `policies_per_hu` groups | groups |
| T-inland / T-coastal / T-combined | NRI groups (as in Week 2) + `policies_per_hu` groups | groups |
| N1 spec 1 | `paid_per_hu` groups alone, no controls (context) | groups |

- **Headline for N1:** Q5 vs None.
- Tracts with missing housing units are kept in a separate "missing" group; they are not dropped.
- Nothing is dropped after seeing results.

## Deviations log (added after running)

1. **Policies download (2026-12-18).** The policies request sorted by id (`$orderby=id`) returned HTTP 503 from FEMA on every attempt, so this one file was downloaded in unsorted pages. Completeness is still enforced: the download fails if the row count differs from the server count (176,142) or any id repeats. Neither happened.
2. **Block-group code format.** The policies file drops the leading zero of the state code (`60014335001`), while the claims file keeps it (`060014335001`). Codes are left-padded to 12 characters before the tract is taken. Two policy codes belong to other states (NY, PA) and stay unallocated. This is a formatting fix, not a change of definition. It was found because the first run placed 0 policies on CA tracts.

No definition, group, model or gate was changed after seeing results.
3. **Two code bugs fixed after the first model run (no definition changed).**
   - The continuous form had missing values for the 2 applications in tracts without a housing-unit count. They now get the same "missing" indicator the groups form already used.
   - In N3, the missing indicators of the claims measure and the take-up measure were identical columns, which made the design singular. Duplicates are now dropped.

   Neither fix touches the models that ran cleanly the first time.
