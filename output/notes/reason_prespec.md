# Pre-specification: denial-reason models

Written 2026-12-17, **before** any reason-specific model was estimated. The only reason-level numbers seen beforehand are the Week 1 descriptive shares (`output/tables/denial_reasons_by_flood_group.csv`), including the coastal collateral share (18.3% in "None" tracts vs 34.3% in coastal Q5) that this exercise tests. Code: `src/3_models/reason_models.py`. It imports the Week 2 estimator from `src/3_models/denial_models.py`, which was validated there against statsmodels, and does not modify it.

## Question
In tracts with higher flood risk, do denials shift toward **property** reasons (collateral, code 4; insufficient cash, code 5) and away from **borrower** reasons (credit history, code 3; debt-to-income, code 1)?

## Reasons
These four only, each as its own binary outcome (a denial can cite up to four reasons, so the reasons are not mutually exclusive). A reason is "cited" if it appears in any of `denial_reason_1`–`denial_reason_4`.

## Two framings
- **Rate (primary).** Sample: all 243,952 applications matched to an NRI tract. Outcome = 1 if the application was denied **and** the reason was cited. The 31 denials whose only reason is "Exempt" count as 0 for every reason. This does not condition on being denied.
- **Share (descriptive).** Sample: the 22,198 matched denials with at least one reported reason. Outcome = 1 if the reason was cited. This conditions on denial, so a shift can come purely from a change in *who* is denied. It is labeled descriptive everywhere.

## Flood measures and groups
Inland, coastal and combined, using the Week 1/2 tract groups (`week2_common.load_tracts`, verified against `flood_group_bin_edges.csv`), entered as group dummies.
- Inland and combined: reference Q1, headline **Q5 vs Q1**.
- Coastal: reference "None" (no coastal risk). The headline is **Q5 vs None**, because that is the comparison behind the 18% → 34% figure. **Q5 vs Q1** (within tracts that have some coastal risk) is reported as secondary.

## Specifications (fixed in advance; none will be dropped)
1. Flood-risk groups only.
2. + log applicant income (median-filled, with indicators for missing and for zero or negative income) + log loan amount.
3. + log tract median household income (median-filled, with a missing indicator) + county fixed effects + lender (LEI) fixed effects.

Same controls for every reason, measure and framing.

## Estimation
- **Model:** logit. Effects are reported as average marginal effects in **percentage points**, with 95% CIs from the delta method. These are discrete changes from the reference group to each flood group.
- **Standard errors:** clustered by **census tract** (CR1), using the Week 2 functions.
- **Separation:** in spec 3, county and lender groups in which the outcome never varies are dropped (otherwise the logit fixed effect is infinite). For rare reasons this will remove many lenders. N, the number of events (denials citing the reason), the number of clusters and the number of lenders dropped are reported for **every** model. Each cell also reports the number of denials in the top group.
- **Robustness:** a linear probability model on the **full** sample (no dropping), for every model, so the effect of the dropped lenders is visible.

## The test
**Property-minus-borrower contrast** for the headline comparison: Δ = (collateral + insufficient cash) − (credit history + DTI), in percentage points. The covariance across the four separately estimated models comes from tract-clustered influence functions: each model's per-tract score contributions are pushed through its marginal-effect gradient. This cross-model covariance uses the G/(G−1) factor only; the single-model CIs use full CR1. The two differ by (N−1)/(N−K) < 1.01.

**Primary tests (3):** the contrast, rate framing, spec 3, for each flood measure. With three primary tests, a Bonferroni threshold of p < 0.0167 is applied. Everything else (individual reasons, other specs, share framing) is descriptive support. No other cell will be promoted to a headline after the fact.

## Decision rules (written now, applied mechanically)
- **"Rose":** the spec-1 estimate is positive and its 95% CI excludes zero.
- **"Survived controls":** the spec-3 estimate has the same sign as spec 1, its 95% CI excludes zero, and it keeps at least half of its spec-1 size.
- **"Died at spec 2":** a reason that rose at spec 1, but whose spec-2 CI includes zero or whose spec-2 size is less than half of spec 1.
- **Income artifact flag:** if a property-reason effect shrinks by more than half from spec 1 to spec 2 (the only change being applicant income and loan amount), it is flagged as plausibly an income artifact.
- **Share vs rate:** if the share framing shows a shift but the rate framing does not, that is reported as a change in the mix of who is denied, not as evidence that flood risk generates property-based denials.

A null result is an acceptable answer.

---

## Deviations log (added after the first run, before results were interpreted)

The first run (2026-12-17) surfaced two mechanical estimation problems. Neither fix changes the specification, the controls, the samples by design, or the tests. Both are standard handling (fixest does the same).

1. **Separation on a missing-value indicator.** In the four insufficient-cash logits at spec 3 (and potentially elsewhere), no application in tracts with suppressed tract income was denied for insufficient cash. The indicator's coefficient diverged (to −166), so the strict convergence rule was never met, although the score was ~1e-16 and the flood estimates were unaffected. **Fix:** in logits, rows whose binary missing-value indicator (income missing, income ≤ 0, tract income missing) perfectly predicts the outcome are dropped. The count is reported per model (`n_rows_dropped_separation`).
2. **Duplicate fixed-effect columns.** In the share sample, Sierra County (06091) has denials from only one lender, and that lender has denials only there, so the county and lender dummies are identical. The full-sample LPM matrix was singular and the run crashed. **Fix:** any fixed-effect dummy identical to an earlier one is dropped and logged (`fe_duplicates_dropped`). Flood coefficients are unaffected.

The first run's partial log was preserved as `output/reason_models_log_run1.txt`. Its rate-framing contrasts are reproduced in the final run.
