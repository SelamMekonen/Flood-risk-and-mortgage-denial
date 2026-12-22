# Flood Risk and Mortgage Denials: California 2024

Are home-purchase mortgage applications in higher flood-risk census tracts denied more often? And when they are denied, do lenders' stated reasons point to the **property** (collateral, insufficient cash) or to the **borrower** (credit history, debt-to-income)?

Term paper for a graduate course in data science for banking and insurance. It uses public HMDA loan records (244,346 California home-purchase applications, 2024) matched to FEMA's National Risk Index flood-loss estimates by census tract.

**Start here:** [`term_paper_walkthrough.ipynb`](term_paper_walkthrough.ipynb) walks through every step with its saved outputs, in the order of the paper.

## Main findings

- **Overall denial:** no reliable relationship with flood risk. With full controls and county and lender fixed effects, the top inland flood-risk quintile differs from the bottom by −0.31 denials per 100 applications (95% CI −0.75 to +0.14).
- **Denial reasons:** applications in coastal-risk tracts are denied for collateral more often, by +1.60 per 100 in the top coastal group. The pre-specified property-minus-borrower contrast is +1.68 (p = 0.016, against a Bonferroni threshold of 0.0167).
- **But not flood hazard:** in California the collateral gap is as large in the lowest-risk coastal tracts as in the riskiest. It survives controls for house price, loan-to-value and housing age.
- **Robustness:** using real NFIP flood-insurance claims instead of FEMA's modeled hazard gives no robust link to denial. Lenders do not charge higher rates in flood-risk tracts instead of denying.
- **Florida 2024 is different:** there, coastal denials (+3.99 per 100) and collateral denials (+2.79) rise with coastal risk.

All estimates are associations, not causal effects; see Section 3.8 of the paper.

## Repository layout

| Path | Contents |
|---|---|
| `term_paper_walkthrough.ipynb` | Walkthrough notebook (loads saved outputs; runs in seconds) |
| `paper/` | Paper sections in Markdown (Introduction, Data, Methods, Results, Conclusion) |
| `src/` | All code, in numbered folders by pipeline stage (see [`src/README.md`](src/README.md)) |
| `output/tables/` | Every table the paper cites (CSV) |
| `output/figures/` | Figures |
| `output/notes/` | Pre-specification notes (written before results) and deviation logs |
| `output/*_log.txt` | Log of each pipeline step |
| `run_all.sh` | Rebuilds everything from scratch |

## Reproducing the results

Raw data is not in this repository (about 600 MB); `run_all.sh` downloads it from public sources.

```bash
./run_all.sh          # creates .venv, downloads data, runs every step (~15-20 minutes)
```

To re-execute the notebook after the pipeline has run:

```bash
.venv/bin/jupyter nbconvert --to notebook --execute --inplace term_paper_walkthrough.ipynb
```

Requires Python 3.9+ (developed on 3.9) and the packages in `requirements.txt`. A Census API key is optional (`CENSUS_API_KEY`); without one, the keyless ACS Summary File is used.

## Data sources

- **HMDA 2024** (and Florida 2024, California 2022-2023), CFPB Data Browser API
- **FEMA National Risk Index** v1.20, census tracts
- **FEMA OpenFEMA:** NFIP claims and policies, disaster declarations
- **American Community Survey** 2023 5-year estimates, Census Bureau
- **Census tract relationship files** (2000→2010→2020)

## Methods worth noting

- **Custom fixed-effect logit:** sparse Newton estimation with county and lender fixed effects, tract-clustered (CR1) standard errors and average marginal effects. It is validated against `statsmodels` on a subsample (`src/3_models/denial_models.py`, `validate()`).
- **Census tract crosswalk:** NFIP claims coded to 2000 or 2010 tracts are allocated to 2020 tracts by shared land area (`src/4_robustness/nfip_measures.py`).
- **Pre-specification:** every model family was written down before it was run, with deviations logged in `output/notes/`.
