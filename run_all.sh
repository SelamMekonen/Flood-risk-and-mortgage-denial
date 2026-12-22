#!/usr/bin/env bash
# Re-run the full pipeline. Usage: ./run_all.sh   (creates .venv on first run)
# Downloads skip files that already exist in data/raw. The models take a while
# (the lender fixed-effect logits dominate). Full run: about 20 minutes.
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || { python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; }
PY=.venv/bin/python

# Scripts live in numbered folders under src/ and import each other by name
# (e.g. "from denial_models import ..."). PYTHONPATH tells Python to look in every folder.
export PYTHONPATH="src/common:src/1_data:src/2_descriptives:src/3_models:src/4_robustness:src/5_extensions"
run() { $PY "src/$1" "${@:3}" > "output/$2_log.txt" 2>&1; }   # run <script> <log name> [args]

# ---- Week 1: data, sample, merge, descriptives
$PY src/1_data/download.py                     # raw data -> data/raw (skips existing files)
run 1_data/clean_hmda.py          clean_hmda
run 1_data/join.py                join
run 2_descriptives/descriptives.py descriptives
run 1_data/manifest.py            manifest

# ---- Week 2 downloads: NFIP claims + policies in force 2024-07-01, ACS housing units and
#      year built, Census tract relationship files (the full-2024 "policies" step is not used)
run 1_data/download_nfip.py       download_nfip  claims policies_inforce penetration housing census_rel acs_age

# ---- Week 2: fixed-effect diagnostics, denial models, denial-reason models
run 2_descriptives/fe_diagnostic.py  fe_diagnostic
run 2_descriptives/flood_variance.py flood_variance
run 3_models/denial_models.py        denial_models
run 3_models/reason_models.py        reason_models

# ---- Robustness: post-hoc collateral checks (added after seeing the pre-specified results), NFIP
run 4_robustness/collateral_price_check.py collateral_price_check
run 4_robustness/collateral_age_check.py   collateral_age_check
run 4_robustness/nfip_measures.py          nfip_measures
run 4_robustness/nfip_models.py            nfip_models

# ---- Extensions (2026-12-21): loan pricing, Florida 2024, 2023 California storms
# Plan: output/notes/extensions_prespec.md. Downloads keep only sample rows (disk space).
run 1_data/ext_download.py        ext_download
run 5_extensions/ext_pricing.py   ext_pricing
run 5_extensions/ext_florida.py   ext_florida
run 5_extensions/ext_storms.py    ext_storms

echo "Done. Logs in output/*_log.txt, tables in output/tables, figures in output/figures."
