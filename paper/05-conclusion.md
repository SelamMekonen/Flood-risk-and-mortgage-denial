# 5. Conclusion

<!-- Number sourcing: every number below is followed by an HTML comment naming the output/ file it comes from. -->

This paper asked whether California home-purchase applications in higher flood-risk census tracts were denied more often in 2024, and whether lenders' stated reasons pointed to the property rather than the borrower.

**Overall denials.** The first answer is no.
- Across 235,809 applications in the primary specification, <!-- output/tables/denial_models.csv --> the highest inland flood-risk quintile is denied at a rate statistically indistinguishable from the lowest: −0.31 percentage points [−0.75, +0.14]. <!-- output/tables/denial_models.csv -->
- The same holds for coastal and combined flooding, under every missing-data treatment, with either estimator, and when the modeled NRI hazard is replaced by realized NFIP claims.

**Denial reasons.** The second answer is more specific, and it needs to be stated carefully.
- **Inland:** flood risk does not shift denials toward the property.
- **Coastal:** applicants in coastal-risk tracts are denied for collateral more often than comparable applicants elsewhere, about 1.6 extra collateral denials per 100 applications in the top coastal group. <!-- output/tables/denial_reason_models.csv --> The gap survives applicant income, loan size, tract income, county and lender. In post-hoc checks it also survives house price, loan-to-value and housing age.
- **The gap does not follow coastal flood hazard.** It appears in the coastal tracts with the least expected flood loss, and the riskiest coastal tracts are not distinguishable from those. **This is an association with coastal neighborhoods. The data do not support flood risk as its explanation.** The pre-specified test of a property-side shift in coastal tracts passed its threshold only narrowly (p = 0.016 against 0.0167), <!-- output/tables/denial_reason_contrast.csv --> and its linear-probability counterpart did not.

**Extensions.** Three pre-specified extensions sharpen the picture (Section 4.5).
- *Pricing:* lenders do not price flood risk into the rate spread instead of denying. With full controls, the top inland quintile pays −0.23 basis points [−1.85, +1.40] relative to the bottom. <!-- output/tables/ext_pricing_models.csv -->
- *2023 storms:* denials did not rise after the 2023 California winter storms in the counties designated for household assistance (2024: −0.36 points [−0.94, +0.23]). <!-- output/tables/ext_storms_models.csv -->
- *Florida:* the result differs from California's. There, overall and collateral denials rise with coastal risk, by +3.99 [+3.22, +4.75] and +2.79 [+2.25, +3.32] points in the top coastal group. <!-- output/tables/ext_florida_models.csv --> Borrower-side debt-to-income denials rise too. So the California finding that coastal collateral denials do not follow coastal hazard does not carry over to Florida, and it should not be read as a general result.

**Limits of the design.** Three limits apply to all of this.
- *Flood risk is not randomly assigned,* and county and lender fixed effects do not remove sorting across tracts within a county.
- *Flood risk is measured at the tract,* not the property. That biases estimates toward zero, so the null results on overall denial are weaker evidence of no relationship than they would be with property-level data.
- *Public HMDA has no credit score.* The reason analysis was designed partly for this reason, since selection on credit should appear as credit-history denials, not collateral.

These findings neither contradict nor test the property-level evidence of Blickle, Perry and Santos (2024). Their design sees what this one cannot: the address, the credit score, and the property's own flood risk.

**What would settle the coastal question.** Distinguishing the remaining explanations would require property-level data: property type (condominium or single-family), appraisal outcomes, and whether the property lies in a FEMA Special Flood Hazard Area. Public HMDA cannot answer this, but confidential HMDA matched to appraisal records could. Until then, the defensible statement is narrow: in California in 2024, lenders cited collateral more often for applications in coastal neighborhoods, and the publicly observable flood hazard does not explain why. In Florida, where coastal exposure is far more widespread, denials do track coastal hazard. Whether that reflects flood risk itself or something that travels with it, such as insurance costs, is the natural next question.
