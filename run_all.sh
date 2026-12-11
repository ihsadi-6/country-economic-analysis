#!/usr/bin/env bash
# Runs the whole pipeline: (fetch) -> load DB -> analysis -> ML -> tests.
#
#   bash run_all.sh            use the World Bank data already in data/raw/ (no internet needed);
#                              downloads it first only if data/raw/ is missing
#   bash run_all.sh --refresh  re-download fresh data from the World Bank API
#   bash run_all.sh --sample   synthetic offline data, for testing only (not real results)
set -euo pipefail
cd "$(dirname "$0")"

if [[ "${1:-}" == "--sample" ]]; then
  echo "== 1/5 Generate SYNTHETIC sample data"; python3 src/fetch_data.py --sample
elif [[ "${1:-}" == "--refresh" || ! -f data/raw/manifest.json ]]; then
  echo "== 1/5 Fetch data from World Bank API"; python3 src/fetch_data.py
else
  echo "== 1/5 Using included raw data in data/raw/ (run with --refresh to re-download)"
fi
echo "== 2/5 Load database";    python3 src/load_db.py
echo "== 3/5 Analysis";         python3 src/analysis.py
echo "== 4/5 ML experiments";   python3 src/model.py
echo "== 5/5 Tests";            python3 tests/test_pipeline.py
echo "Done. See results/ and figures/."
