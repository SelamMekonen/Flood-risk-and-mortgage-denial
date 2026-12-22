# NFIP robustness check: plain-language findings

<!-- Numbers from output/tables/nfip_tract_measures.csv, nfip_crosswalk_summary.csv, nfip_nri_correlations.csv, nfip_any_claim_by_nri_group.csv, nfip_robustness_models.csv, and (for the NRI comparison) denial_models.csv. Plan fixed in advance: output/notes/nfip_prespec.md (deviations logged at the end of that file). Scripts: src/4_robustness/nfip_measures.py, src/4_robustness/nfip_models.py. Logs: output/nfip_measures_log.txt, output/nfip_models_log.txt. -->

> **Caveat:** NFIP claims exist only where NFIP policies exist. Claims per housing unit therefore measures insurance take-up as well as flood hazard. It checks the NRI measure; it is not a better version of it.

## Bottom line

- **Realized flood claims tell the same story as the NRI hazard model: no clear link between flood risk and mortgage denial.**
- One headline estimate is nominally positive: tracts with the most claim dollars per home show about +0.65 more denials per 100 applications. But:
  - it barely clears zero;
  - it does not grow steadily across groups;
  - it is zero before controls;
  - a closely related measure (claim *counts*) points the other way in its continuous form.
- **Flood insurance take-up** (policies per home) has at most a small, borderline association with denial. Adding it barely moves the NRI estimates.

## What was built

The public FEMA files carry a census **block-group** code, so everything is measured per census tract (the brief allowed county or ZIP as a fallback; neither was needed). Codes from older census years were mapped to 2020 tracts with Census relationship files, split by land area.

| | Records | Placed on a 2020 tract |
|---|---|---|
| Residential claims, losses 2000–2024 | 13,573 ($298.0M net paid) | 99.6% of dollars (82% already 2020 codes, 18% split over from 2010 tracts) |
| Residential policies in force on 2024-07-01 | 159,108 records (174,196 policies) | 97.7% of policies already 2020 codes; 2.0% split over from 2010 tracts; 0.3% have no code |

Measures per tract, each divided by ACS housing units:
- net claim dollars paid (**primary**);
- number of paid claims;
- policies in force (take-up).

Most tracts (6,928 of the 9,106) had no paid residential claim in 25 years. Each measure is therefore grouped as "None" plus five equal-sized groups of the tracts that had claims (424 tracts each).

## Do realized claims agree with NRI? Yes in direction, weakly in strength

Rank correlation across 9,048 tracts with housing-unit data:

| | NRI inland | NRI coastal | NRI combined |
|---|---|---|---|
| Claim dollars per home | 0.05 | 0.18 | 0.06 |
| Paid claims per home | 0.05 | 0.18 | 0.06 |
| Policies per home | 0.02 | 0.20 | 0.02 |

- The check set in advance (positive correlation with combined NRI) **passes**, but the agreement is weak, especially inland.
- Group averages show the direction more clearly:
  - average claim dollars per home rise steadily across NRI inland groups, from $12.7 to $48.7;
  - the share of tracts with any paid claim rises across coastal groups, from 21% (no coastal risk) to 60% (Q5).
- Weak inland agreement is unsurprising: NRI inland flooding includes heavy-rain flooding, often outside FEMA flood zones where few people insure, so claims there stay low.

## Re-running the main denial model with realized claims

Primary model as in Week 2: all applicant, loan, property and tract controls, county and lender fixed effects, 235,809 applications, 22,204 denials, standard errors clustered by tract. Effects are **extra denials per 100 applications** relative to tracts with no paid claims, 95% CI in brackets.

| Claim dollars per home | Applications (denials) | Main model | Simpler cross-check |
|---|---|---|---|
| Q1 (fewest) | 13,749 (1,198) | −0.07 [−0.67, +0.54] | +0.05 |
| Q2 | 13,540 (1,231) | −0.09 [−0.59, +0.41] | +0.07 |
| Q3 | 11,398 (1,086) | +0.49 [−0.04, +1.02] | +0.54 |
| Q4 | 14,360 (1,379) | +0.36 [−0.17, +0.90] | +0.52 |
| **Q5 (most)** | 10,594 (996) | **+0.65 [+0.03, +1.27]** | +0.66 [+0.07, +1.24] |
| Q5 vs Q1 | | +0.71 [−0.11, +1.54] | +0.61 [−0.17, +1.39] |

How much weight this deserves: **little.**
- **No controls:** the same comparison is +0.04 [−0.71, +0.80]. The gap only appears once controls are added.
- **Shape:** there is no steady rise. The bottom two groups are at zero and the rest bounce around +0.4 to +0.7.
- **Claim counts instead of dollars:** top group +0.45 [−0.21, +1.12], not distinguishable from zero.
- **Continuous versions disagree:** claim dollars give +0.14 per standard deviation [+0.01, +0.27], while claim counts give **−0.08** [−0.15, −0.02]. Two closely related measures point in opposite directions.
- **Adding take-up:** the top-group estimate falls to +0.54 [−0.10, +1.18].

For comparison, the NRI primary model (`denial_models.csv`, spec 6) gives:
- inland −0.31 [−0.75, +0.14];
- coastal top group vs none +0.81 [−0.43, +2.05].

Neither measure gives a robust flood–denial relationship.

## Does flood-insurance take-up matter?

Take-up (policies per home) was added to each NRI model as a separate set of groups.
- **NRI estimates barely move:**
  - inland Q5 vs Q1 −0.37 [−0.82, +0.08] (was −0.31);
  - coastal top vs none +0.65 [−0.59, +1.88] (was +0.81);
  - combined −0.40 [−0.85, +0.06] (was −0.33).
- **Take-up itself:** tracts with the highest take-up have slightly more denials than tracts with the lowest, +0.53 [+0.04, +1.02] alongside inland NRI. Against tracts with *no* policies the gap is +0.47 [−0.03, +0.97]. With claim dollars also in the model, highest vs lowest take-up is +0.31 [−0.20, +0.82].
- That is borderline and not robust. If real, its direction suggests that high-insurance areas are flood-zone areas where lending is somewhat harder, not that insurance makes lending easier. Public HMDA cannot separate those.

## What this means for the paper

- The NRI null result is **not** an artifact of NRI being a model rather than observed losses: realized claims give essentially the same answer.
- The one nominally significant cell (claim dollars, top group) should be reported, because it was the pre-specified headline. It should be reported **with** its fragility:
  - no effect before controls;
  - no dose-response;
  - claim counts and the continuous form disagree.
- State the caveat plainly: claims track where people insure as well as where floods happen.

## Mechanical notes

- **Runs:** all 9 pre-specified models (18 with the simpler cross-checks) converged. The tract measures feed nothing back into Week 1 files.
- **Deviations** (all logged in `nfip_prespec.md`):
  - the policies were downloaded unsorted, because FEMA's server failed on sorted requests; row count and unique ids were verified;
  - the policies file drops the leading zero of the state code, so codes were padded;
  - two code bugs were fixed after the first model run (a missing value in the continuous form, and a duplicated indicator column).
- **Housing units:** 58 tracts have no housing-unit count (only 2 applications). They are kept with their own indicator.
