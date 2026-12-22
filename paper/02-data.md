# 2. Data

<!-- Number sourcing: every number below is followed by an HTML comment naming the output/ file it comes from. Code: src/1_data/download.py, src/1_data/clean_hmda.py, src/1_data/join.py, src/2_descriptives/descriptives.py, src/1_data/manifest.py; re-run with ./run_all.sh. -->

The analysis combines three public sources at the level of the 2020-vintage census tract: application-level mortgage records from HMDA, tract-level flood-hazard estimates from FEMA's National Risk Index (NRI), and tract-level income and population from the American Community Survey (ACS).

## 2.1 Mortgage applications: HMDA

I use the 2024 public HMDA Loan/Application Register (LAR) for California, downloaded from the CFPB HMDA Data Browser API. The API rejected a request that applied all of the sample filters, because it accepts at most two filter criteria per request. I therefore downloaded the full California 2024 file and applied the filters locally. <!-- output/tables/data_sources.csv --> The raw file contains 1,026,119 records. <!-- output/tables/data_sources.csv -->

Each record reports the lender's action, loan and property characteristics, applicant income (in thousands of dollars), a debt-to-income (DTI) ratio, a combined loan-to-value ratio, a property value, up to four denial reasons, and an 11-digit census tract FIPS code. Public HMDA does not report the property address or the applicant's credit score.

## 2.2 Flood risk: FEMA National Risk Index

Flood risk comes from the FEMA National Risk Index, version 1.20.0 (December 2025). <!-- output/tables/data_sources.csv --> FEMA's former NRI download page now redirects to its Resilience Analysis and Planning Tool. I therefore retrieved the census-tract table from FEMA's official NRI feature service, along with FEMA's data dictionary, metadata, and glossary for the same release. The table covers 9,106 California tracts <!-- output/tables/data_sources.csv --> drawn on 2021 TIGER/Line boundaries, which are 2020 census tracts. <!-- output/tables/data_sources.csv --> HMDA 2024 also uses 2020 tract definitions.

The NRI reports two flood hazards separately:

- **Inland flooding** (`IFLD_`). In v1.20 this hazard replaces the "riverine flooding" hazard of earlier releases. FEMA's glossary defines it as water overflowing natural or constructed channels (fluvial flooding) *or* excessive rainfall overwhelming drainage systems (pluvial flooding). It is therefore broader than riverine flooding. I refer to it as "inland flooding" throughout and do not treat it as riverine-only.
- **Coastal flooding** (`CFLD_`). This hazard is reported as "Not Applicable" for 2,531 tracts in non-coastal counties, <!-- output/tables/data_sources.csv --> equals zero for 5,890 tracts, <!-- output/tables/data_sources.csv --> and is positive for only 685 tracts. <!-- output/tables/data_sources.csv --> I set "Not Applicable" to zero.

For each hazard, the flood-risk measure is the **Expected Annual Loss Rate for buildings** (`IFLD_ALRB`, `CFLD_ALRB`): the expected share of building value lost to that hazard each year. I use the rate rather than the dollar Expected Annual Loss or the hazard-specific Risk Index for two reasons. Dollar loss scales with the value of the building stock, so it is mechanically higher in expensive tracts. The Risk Index adjusts losses for social vulnerability and community resilience, which are themselves correlated with income and race. FEMA describes the loss rate as a measure of hazard intensity that does not depend on a community's exposure value. A combined measure adds the inland and coastal rates.

## 2.3 Tract income and population: ACS

Tract median household income (table B19013) and total population (table B01003) come from the 2019–2023 ACS 5-year estimates. The Census Data API now rejects requests without a key, so I took the identical estimates from the Census Bureau's table-based Summary File. <!-- output/tables/data_sources.csv --> The file covers 9,129 California tracts. <!-- output/tables/data_sources.csv --> Median income is suppressed for 103 of the NRI tracts, <!-- output/tables/data_sources.csv --> and those tracts are missing in tract-income statistics. ACS top-codes median household income, which is visible as a ceiling in Figure 3.

## 2.4 Sample definition

The sample keeps applications that reached an underwriting decision: loans originated (action 1), applications approved but not accepted (action 2), and applications denied (action 3). It drops withdrawn applications, files closed for incompleteness, purchased loans, and preapproval requests, none of which involve an underwriting decision on a specific application. It is further restricted to first-lien, home-purchase loans for principal residences secured by site-built structures with one to four units. The outcome is `denied = 1` if the application was denied and 0 otherwise. Table 1 reports the row counts at each step.

**Table 1. Sample construction** <!-- output/tables/hmda_waterfall.csv -->

| Step | Rows remaining | Rows dropped |
|---|---:|---:|
| Raw California 2024 LAR | 1,026,119 | — |
| Action taken ∈ {1, 2, 3} | 727,911 | 298,208 |
| Home purchase | 310,494 | 417,417 |
| First lien | 297,992 | 12,502 |
| Principal residence | 259,312 | 38,680 |
| Site-built | 244,350 | 14,962 |
| 1–4 units | 244,346 | 4 |

The final sample contains 244,346 applications: <!-- output/tables/sample_summary.csv --> 214,010 originated, 8,038 approved but not accepted, and 22,298 denied, <!-- output/tables/sample_summary.csv --> for an overall denial rate of 9.1%. <!-- output/tables/sample_summary.csv --> The median applicant income is $169,000 overall, $140,000 among denied applicants, and $172,000 among applicants who were not denied. <!-- output/tables/sample_summary.csv -->

**Variable handling.** Census tract codes are read and stored as 11-character strings so that leading zeros survive. Applicant income is reported in thousands of dollars and is converted to dollars. Reported income is zero or negative for 913 applications <!-- output/tables/sample_summary.csv --> and missing for 2,391. <!-- output/tables/sample_summary.csv --> These records are retained. In the models, their log income is set to the sample median and flagged with indicators, or they are dropped in the complete-case treatment (Section 3.5). HMDA reports DTI as exact integers from 36 to 49 and as bands below and above that range ("<20%", "20%-<30%", "30%-<36%", "50%-60%", ">60%"). I therefore treat DTI as an ordered categorical variable, not a number.

**Denial reasons.** Denial-reason codes follow the FFIEC public LAR data dictionary: 1 debt-to-income ratio; 2 employment history; 3 credit history; 4 collateral; 5 insufficient cash (down payment, closing costs); 6 unverifiable information; 7 credit application incomplete; 8 mortgage insurance denied; 9 other; 10 not applicable. <!-- output/tables/hmda_denial_reason_codebook.csv --> The 2024 file also contains the code 1111 ("Exempt"), used by partially exempt reporters. For 31 denied applications the only denial-reason entry is "Exempt", <!-- output/tables/sample_summary.csv --> so these are excluded from reason shares. That leaves 22,267 denied applications with at least one reported reason, <!-- output/tables/sample_summary.csv --> of which 4,516 cite more than one. <!-- output/tables/sample_summary.csv --> Because a denial can cite several reasons, reason shares are computed as the share of denials that cite a given reason, and they can sum to more than one.

In HMDA, code 8, "mortgage insurance denied", refers to the mortgage default insurance that protects the lender (private mortgage insurance or government mortgage insurance), not to hazard or flood insurance on the property. Regulation C's official commentary on reasons for denial (Supplement I to Part 1003, comments 4(a)(16)-1 to -4) does not define the individual codes, so this reading rests on the code's wording rather than on an explicit regulatory definition. HMDA has no denial code for hazard or flood insurance. Denials driven by the cost or availability of flood insurance would therefore be reported under collateral, insufficient cash, DTI (if premiums enter the payment), or "other". The paper's insurance channel cannot be read directly from code 8.

**Missing property value and loan-to-value.** Property value, combined loan-to-value, and DTI are reported as "NA" or "Exempt" more often for denied applications than for others (Table 2). In this sample the gap is proportionally large but small in absolute terms. Requiring non-missing property value and loan-to-value would drop 3.8% of denied applications and 2.3% of the others; also requiring DTI would drop 5.5% and 3.0%. <!-- output/tables/hmda_missingness_by_outcome.csv --> Complete-case estimation would therefore remove denied applications selectively. Rather than choosing one way to handle these covariates, the models are run three ways side by side: with missing-indicator categories, without these controls, and on complete cases only (Section 3.5).

**Table 2. Share of applications with the variable missing ("NA" or "Exempt"), by outcome** <!-- output/tables/hmda_missingness_by_outcome.csv -->

| Variable | Denied | Not denied |
|---|---:|---:|
| Property value | 2.9% | 1.1% |
| Combined loan-to-value | 3.0% | 2.1% |
| Debt-to-income | 3.1% | 1.6% |
| Income | 0.9% | 1.0% |
| Property value or CLTV | 3.8% | 2.3% |
| Property value, CLTV, or DTI | 5.5% | 3.0% |

## 2.5 Merging the sources

Applications are merged to the NRI and ACS on the 11-digit tract FIPS code, stored as a string in all three sources. The merge does not change the row count. Table 3 reports the match rates.

**Table 3. Merge of HMDA applications to NRI tracts** <!-- output/tables/join_match_rate.csv -->

| | Total | Matched to NRI | Match rate |
|---|---:|---:|---:|
| Applications | 244,346 | 243,952 | 99.84% |
| Applications with a reported tract | 243,952 | 243,952 | 100.00% |
| Unique tracts in HMDA sample | 8,834 | 8,834 | 100.00% |

Every application that reports a tract matches an NRI tract. The 394 unmatched applications are those whose tract is reported as "NA". <!-- output/tables/sample_summary.csv --> Of the NRI tracts, 272 have no applications in the sample. <!-- output/tables/join_match_rate.csv --> Twenty-three ACS tracts have no NRI record; all have zero population, <!-- output/tables/data_sources.csv --> and none has an application. All matched applications also match an ACS tract. <!-- output/tables/join_match_rate.csv -->

**Flood-risk groups.** Risk groups are defined over **tracts** and then assigned to applications, so each tract counts once regardless of how many applications it generates. For inland and combined flooding, the 9,106 NRI tracts are divided into quintiles of the loss rate, with 1,821 or 1,822 tracts each. <!-- output/tables/flood_group_bin_edges.csv --> Most tracts have zero coastal risk, so coastal quintiles cannot be formed over all tracts. The coastal measure therefore has a "None" group of 8,421 tracts and quintiles of 137 tracts each over tracts with a positive rate. <!-- output/tables/flood_group_bin_edges.csv --> The coastal loss rates are small even at the top. The median coastal rate in the highest coastal quintile is below the median inland rate in the lowest inland quintile. <!-- output/tables/flood_group_bin_edges.csv --> Descriptive statistics by group are in `output/tables/denial_rate_by_flood_group.csv` and `output/tables/denial_reasons_by_flood_group.csv`.

## 2.6 Limitations

Three constraints of the data shape everything that follows.

First, **public HMDA has no property address**, so flood risk is a tract average and not a property attribute. Flood exposure varies sharply within tracts: a home near a channel or on low ground can face very different risk from one a few blocks uphill. A tract-level measure assigns them the same value. This measurement error attenuates any relationship between flood risk and denial. It also means the paper can describe how outcomes differ *across neighborhoods* with different hazard exposure, but cannot identify how lenders treat a given flood-exposed property. I do not observe whether a property lies in a FEMA Special Flood Hazard Area, where flood insurance is mandatory for federally backed loans, so mandated and voluntary insurance settings cannot be separated.

Second, **public HMDA has no credit score**. Credit history is one of the most important inputs to underwriting and is likely correlated with where applicants buy. Comparisons across flood-risk groups can therefore reflect differences in applicant credit quality that the observed covariates (income, DTI, loan-to-value, loan amount) do not capture. This is one reason the paper emphasizes the composition of denial reasons. Selection on unobserved credit quality should show up mainly as borrower-side reasons, not as collateral.

Third, **the flood and reason measures are coarse**. The NRI loss rates are modeled, long-run hazard estimates, not observed losses or the risk data lenders actually use. The inland-flood measure in the current release combines riverine and rainfall-driven flooding and cannot be separated. Denial reasons are reported by lenders, may be incomplete (partially exempt lenders may report none), and include no category for hazard or flood insurance. Finally, the analysis covers a single state and year. California's coastal flood exposure overlaps with some of its most expensive housing markets, which the models address with applicant-income and tract-income controls (Sections 3.4 and 3.6).
