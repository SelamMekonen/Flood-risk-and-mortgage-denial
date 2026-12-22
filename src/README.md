# Code layout

Folders are numbered in the order the pipeline runs them. `run_all.sh`, in the project folder, runs everything.

| Folder | What it does |
|---|---|
| `common/` | Shared helpers used by many scripts: HMDA code lists, flood-group rules, loaders |
| `1_data/` | Download raw data, clean HMDA, join to FEMA flood risk, record sources |
| `2_descriptives/` | Descriptive tables and figures; how much flood risk varies within counties |
| `3_models/` | Main results: denial models and denial-reason models |
| `4_robustness/` | Post-hoc collateral checks (house price, housing age) and the NFIP claims check |
| `5_extensions/` | Loan pricing, Florida 2024, the 2023 California storms |

Each script writes its tables to `output/tables/` and its log to `output/<script>_log.txt`.

**Running one script on its own.** Scripts import each other by name, so Python needs to be told where all the folders are. From the project folder:

```bash
export PYTHONPATH="src/common:src/1_data:src/2_descriptives:src/3_models:src/4_robustness:src/5_extensions"
.venv/bin/python src/3_models/denial_models.py
```
