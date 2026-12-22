# Do flood-risky neighborhoods get more "property" denials? Plain-language findings

<!-- Every number here comes from output/tables/denial_reason_models.csv, denial_reason_contrast.csv or denial_reason_group_rates.csv. The plan was fixed in advance: output/notes/reason_prespec.md. -->

## Bottom line

- **Inland flooding (rivers and heavy rain): no.** Denials in the riskiest inland neighborhoods do not lean toward the property. If anything they lean slightly the other way, but not by enough to trust.
- **Coastal flooding: one real-looking signal, and only one.** Applicants in the riskiest coastal neighborhoods are denied for **collateral** about twice as often as applicants in neighborhoods with no coastal risk. That gap **does not shrink when you account for income**, and it holds when comparing applicants in the same county with the same lender. The other three reasons do not follow the story:
  - "insufficient cash" does not rise;
  - the drop in "credit history" denials is mostly explained by coastal buyers earning more.
- **Update after the extra check:** house price and loan-to-value do not explain the collateral gap either. But the gap also shows up in coastal neighborhoods with essentially no flood hazard, so it looks like a *coastal-neighborhood* effect, not a *flood* effect (see "Extra check" below).
- **Update after the second extra check:** the age of the neighborhood's housing does not explain the gap either (+1.60 → +1.47 per 100 with housing age; +1.52 with housing age, price and loan-to-value). See "Second extra check" below.
- **Would I bet that coastal *flood risk* causes this? Not much.** I would bet that coastal neighborhoods see more collateral denials. I would not bet that flood hazard is the reason: the effect does not grow steadily with the hazard, and it barely clears the bar set in advance.

## How to read the numbers

- **"Per 100 applications"** (the main measure): out of every 100 people who applied for a mortgage, how many were denied *and* had that reason written down. This counts everyone who applied, so it isn't distorted by who happened to get denied.
- **"Share of denials"** (the descriptive measure): out of every 100 *denied* people, how many had that reason. This is where the original "18% → 34%" coastal figure came from. It can move simply because a different mix of people gets denied, so it is only background.
- **Three levels of comparison:**
  1. **Raw:** no adjustments.
  2. **+ Income:** comparing applicants with similar incomes and loan sizes.
  3. **+ Neighborhood, county, lender:** also similar neighborhood incomes, the same county, and the same lender.
- A result **"survived"** if it is still clearly different from zero at level 3, with the same sign and at least half its original size. These rules were written down before running anything.
- **Groups:** the "riskiest" group is the top fifth of neighborhoods by flood risk. For coastal, the comparison is the top fifth of coastal-risk neighborhoods against neighborhoods with **no** coastal risk.
- **How thin the data is:** in the top coastal group there are **2,698 applications and 230 denials**. Only **79** of those denials cite collateral, and only **13** cite credit history. Most coastal numbers below rest on a few dozen denials.

## Coastal flooding, reason by reason

Top coastal group vs neighborhoods with no coastal risk. Change in denials per 100 applications (95% range in brackets).

| Reason | Side | Raw | + Income | + Neighborhood, county, lender | Denials citing it in top group |
|---|---|---|---|---|---|
| Collateral | Property | **+1.26** [+0.42, +2.10] | **+1.61** [+0.68, +2.53] | **+1.60** [+0.61, +2.58] | 79 of 230 |
| Insufficient cash | Property | −0.33 [−0.68, +0.02] | −0.32 [−0.68, +0.04] | −0.16 [−0.68, +0.36] | 21 of 230 |
| Credit history | Borrower | **−0.37** [−0.62, −0.12] | −0.24 [−0.55, +0.07] | −0.17 [−0.58, +0.24] | 13 of 230 |
| Debt-to-income | Borrower | −0.43 [−1.17, +0.31] | −0.20 [−0.97, +0.56] | −0.08 [−1.01, +0.85] | 95 of 230 |

Samples: raw and + income use all 243,952 applications. At the third level the sample is 198,683 to 229,774 depending on the reason, because lenders who never deny for that reason have to be left out. In that sample the top group has 2,440 applications for the collateral model.

**Collateral: rose, survived, did not die at the income step.**
- In neighborhoods with no coastal risk, 1.67 of every 100 applications are denied for collateral; in the top coastal group it is 2.93.
- After all adjustments the gap is 1.6 per 100, about double the baseline.
- Accounting for income made the gap slightly **bigger**, not smaller, so this is not an income artifact.
- **Would I bet on it?** On "coastal neighborhoods see more collateral denials": moderately yes. On "because of flood risk": weakly (see below).

**Insufficient cash: did not rise.**
- It goes slightly the wrong way and is never clearly different from zero.
- The property story needed this to rise along with collateral. It didn't.
- **Bet:** no.

**Credit history: fell, but that is income.**
- In the raw numbers, coastal-risk neighborhoods have fewer credit-history denials (−0.37 per 100).
- Once you compare people with similar incomes, most of that disappears and it is no longer distinguishable from zero.
- This is exactly the concern you raised: higher earners are rarely denied for credit. **Flag: income artifact.**
- **Bet:** no flood effect.

**Debt-to-income: no change.**
- Never clearly different from zero, and it shrinks toward zero as income is accounted for.
- **Bet:** no.

### Why I don't read the collateral gap as a flood effect

1. **It doesn't grow with the hazard.** After all adjustments, extra collateral denials per 100 compared with no-coastal-risk neighborhoods:

   | Coastal group | Extra collateral denials per 100 |
   |---|---|
   | Q1 | +0.74 |
   | Q2 | +0.22 |
   | Q3 | +0.19 |
   | Q4 | +0.76 |
   | Q5 | +1.60 |

   The hazard in Q5 is roughly 1,600 times that in Q1. Yet Q1, where the coastal flood risk is essentially zero, already shows about half the Q5 gap. The top-vs-bottom difference *within* coastal-risk neighborhoods (+0.86 per 100) could easily be zero. This looks more like "being in a coastal neighborhood" than "being exposed to coastal flooding."
2. **Coastal neighborhoods differ in other ways.** The plan for this exercise did not adjust for **house price or loan-to-value**. A collateral denial usually means the appraisal came in low. Expensive coastal markets with unusual properties are a plausible reason for low appraisals that has nothing to do with flooding. I have not tested this, because it wasn't in the plan; it's the obvious next check.
3. **It only just clears the bar.** The pre-registered test (collateral plus cash, minus credit plus debt-to-income) gives +1.68 per 100 [+0.32, +3.05] at full adjustment, p = 0.016. The bar set in advance was 0.0167, so it passes by a hair. The same test with a simpler model on all applications gives +1.06 [−0.12, +2.24], p = 0.079, which does **not** pass. The headline is fragile.
4. **The test passes only because of collateral.** Insufficient cash moves the wrong way. The borrower side falling is mostly income.

### What happened to the 18% → 34%

- Among denials only, the collateral share is 18.3% in no-coastal-risk neighborhoods and 34.3% in the top coastal group (79 of 230).
- Modeled the same way, the gap is:
  - **+16.1 points** raw;
  - **+15.5** after income;
  - **+8.1** [+2.1, +14.2] after neighborhood, county and lender.
- **About half of the 18 → 34 jump disappears once you compare applicants in the same county with the same lender.** Part of the rest comes from other denial reasons falling (fewer credit-history denials among high earners), which pushes collateral's share up without any extra collateral denials.
- Report the per-100-applications version, not the share.

## Inland flooding (and combined, which is nearly identical)

Top fifth vs bottom fifth of neighborhoods by inland flood risk, change per 100 applications at full adjustment:

| Reason | Raw | Full adjustment | Verdict |
|---|---|---|---|
| Collateral | −0.19 [−0.46, +0.09] | −0.31 [−0.62, +0.01] | Did not rise; if anything slightly lower |
| Insufficient cash | **−0.18** [−0.32, −0.03] | −0.09 [−0.29, +0.10] | Fell at first (opposite of the story), gone after adjustment |
| Credit history | +0.04 [−0.10, +0.18] | −0.03 [−0.19, +0.13] | Flat |
| Debt-to-income | +0.17 [−0.18, +0.52] | +0.02 [−0.28, +0.33] | Flat |

- The pre-registered test is −0.39 per 100 [−0.87, +0.09], p = 0.11.
- **No shift toward the property.** The top inland group has 47,895 applications and 4,296 denials, so this is a well-measured null, not a thin one.
- The combined (inland + coastal) measure gives the same answer (−0.41, p = 0.095), because inland risk dominates it.

## Anything that looks like an artifact of income

- **Yes:** the fall in credit-history denials in coastal neighborhoods. It mostly disappears once income is accounted for.
- **Yes, partly:** the 18% → 34% collateral share. Part of it comes from fewer *other* denials among high-earning coastal applicants, and half of it disappears with county and lender comparisons.
- **No:** the collateral rate itself. Accounting for income made it slightly larger. Its most likely confounder is **house price or appraisal**, not income, and that has not been tested.

## Extra check, added after seeing the results: does house price or loan size explain the collateral gap?

<!-- Numbers from output/tables/collateral_price_check.csv and collateral_price_check_context.csv; code src/4_robustness/collateral_price_check.py. This check was NOT in the advance plan. -->

**Why check:** coastal-risk applicants buy much pricier homes. The median house price is about $1.0–1.2 million in coastal-risk groups vs $695,000 elsewhere. A collateral denial usually means a low appraisal, so price was the obvious suspect. Loan-to-value is not different: the median is 80% in every group.

**What I added:** house price, and how much of the price is borrowed (loan-to-value), on top of everything in the main comparison.

**Result: the collateral gap does not go away.**

| Comparison | Top coastal group vs no coastal risk, extra collateral denials per 100 applications |
|---|---|
| Main comparison (neighborhood, county, lender) | +1.60 [+0.61, +2.58] |
| Same, plus house price and loan-to-value | **+1.64 [+0.67, +2.60]** |
| Income and loan size, plus price and loan-to-value (no county/lender) | +1.94 [+0.93, +2.94] |
| Simpler cross-check model, full sample, everything included | +1.45 [+0.61, +2.29] |

Same samples as before: 211,538 applications in the most-adjusted version, with 79 collateral denials among 218 denials in the top coastal group.

**But it makes the "is this really flooding?" problem sharper.** With price controlled, extra collateral denials per 100 by coastal group are:

| Coastal group | Extra collateral denials per 100 |
|---|---|
| Q1 | **+1.01** [+0.07, +1.95] |
| Q2 | +0.43 |
| Q3 | +0.17 |
| Q4 | +0.91 |
| Q5 | **+1.64** [+0.67, +2.60] |

- The **lowest** coastal group, where flood hazard is essentially zero, now shows a clear gap of its own.
- Top vs bottom *within* coastal-risk neighborhoods is +0.63 [−0.69, +1.94], indistinguishable from zero.

**What this means in plain terms:**
- **House prices are ruled out as the explanation.** The extra collateral denials in coastal neighborhoods are not about pricier homes, bigger loans, higher incomes, a particular county, or a particular lender.
- **Flood hazard is still not supported as the explanation.** The extra denials appear in coastal neighborhoods with and without real flood exposure.
- The finding is best described as a **coastal-neighborhood collateral gap**, not a flood-risk collateral gap.
- Candidate explanations we can't test with public HMDA include condos and unusual properties, which are common near the coast and are harder to appraise; we can't see property type beyond "1–4 units, site-built". Other candidates are coastal permitting or zoning issues, and older housing stock. (Housing age was then checked: see the next section.)
- **Would I bet on it?** That coastal-neighborhood applicants get more collateral denials than otherwise similar applicants: **yes, fairly confidently** (it survives every set of controls tried). That flood risk is the reason: **no**.

Inland and combined: adding price and loan-to-value changes nothing. They stay flat (inland −0.25 per 100 [−0.55, +0.06] at full adjustment).

## Second extra check, also added after seeing the results: does the age of the housing explain the collateral gap?

<!-- Numbers from output/tables/collateral_age_check.csv and collateral_age_check_context.csv; script src/4_robustness/collateral_age_check.py; log output/collateral_age_check_log.txt. NOT part of the pre-specified plan. -->

**Why check it:** older homes are more likely to have condition problems an appraiser flags, and coastal neighborhoods have older housing.

- In neighborhoods with no coastal risk, 53% of homes were built in 1980 or later.
- In the five coastal-risk groups, it is 38–45%.
- The median build year is 1980 with no coastal risk vs 1971–1977 in the coastal groups.

**How it was measured (fixed before running):** for each tract, from the Census ACS 2019–2023 "year structure built" table:
- the share of homes built before 1960;
- the share built 1960–1979.

Homes built in 1980 or later are the comparison. Two tracts (2 applications) have no housing-age data and are flagged.

**Result: the collateral gap stays.**

| Comparison | Top coastal group vs no coastal risk, extra collateral denials per 100 applications |
|---|---|
| Main comparison (neighborhood, county, lender) | +1.60 [+0.61, +2.58] |
| Same, plus housing age | **+1.47 [+0.50, +2.44]** |
| Same, plus housing age, house price and loan-to-value | +1.52 [+0.56, +2.48] |
| Income and loan size, plus housing age (no county/lender) | +1.45 [+0.56, +2.34] |
| Simpler cross-check model, full sample, housing age included | +1.34 [+0.49, +2.19] |

Most-adjusted sample: 211,536 applications; 79 collateral denials among 218 denials in the top coastal group.

**Older housing goes the wrong way to explain it.**
- Comparing neighborhoods in the same county, a tract with 10 percentage points more pre-1960 homes has *fewer* collateral denials: −0.13 per 100 [−0.17, −0.09] (simpler cross-check model).
- Without the county comparison the sign flips to positive (+0.06 per 100). Between counties, older-housing areas see more collateral denials; within a county, they see fewer.
- Coastal neighborhoods are older, so if anything, controlling for age should make their gap *larger*, not explain it away. It shrinks only slightly (1.60 → 1.47).

**The "is it flooding?" picture is unchanged.**
- With housing age, price and loan-to-value all controlled, the lowest coastal group again shows a gap of its own: +0.98 [+0.06, +1.91].
- Top vs bottom coastal group is +0.54 [−0.76, +1.83], indistinguishable from zero.

**Inland and combined:** adding housing age leaves them flat to slightly negative.
- Inland top vs bottom group: −0.38 per 100 [−0.69, −0.06] with housing age; −0.31 [−0.62, +0.00] with price and loan-to-value added.
- That negative estimate edges past zero in one version only. It is a check added after the fact, not a pre-planned test, and I would not read anything into it.

**What this means:**
- Housing age joins income, house price, loan size, county and lender on the list of things that do **not** explain the coastal collateral gap.
- The remaining untestable candidates are property type (condos, unusual or hard-to-appraise homes) and local coastal permitting or zoning. Public HMDA cannot separate these.

## Mechanical notes

- All 72 main models (4 reasons × 2 measures of denial × 3 flood types × 3 levels), and the 72 simpler cross-check models, finished cleanly.
- Two technical fixes were needed after the first run (logged in `reason_prespec.md`); neither changed any number in the main results:
  - 121 applications (8 in the among-denials version) were set aside in the fully adjusted insufficient-cash models, because no one in tracts with missing neighborhood income was denied for that reason;
  - one county–lender pair (Sierra County) was handled as a single group.
- **Next step, if you want it:** re-run the collateral comparison adding house price and loan-to-value. Label it as an extra check added after seeing these results, not part of the original plan.
