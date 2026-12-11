# Does Country Size Predict Wealth?

**A data management + ML pipeline built on World Bank indicators.**

Large countries have large economies, but are their people richer? This project
collects World Bank data on ~200 countries, stores it in a normalized SQL
database, and tests how well **size** (population, land area, density) predicts
**wealth** (GDP per capita, income group). It compares size against geography
and development indicators using cross-validated ML models.

📄 **Full write-up:** [REPORT.md](REPORT.md)

## Pipeline

```
World Bank API ──► data/raw/*.json ──► SQLite (normalized schema) ──► SQL views ──► pandas / scikit-learn
  fetch_data.py        (raw, untouched)     load_db.py + schema.sql      views.sql       analysis.py, model.py
                                            cleaning + load_log          queries.sql      → results/, figures/
```

| Component | What it covers | Files |
|---|---|---|
| **Data collection** | Paginated REST API client with retries; raw responses + manifest saved for provenance | `src/fetch_data.py` |
| **Database (SQL)** | Normalized schema (5 tables), PK/FK/CHECK constraints, index, load log; window-function views (`ROW_NUMBER`, `NTILE`), pivot view, data-completeness view, 8 analysis queries | `sql/schema.sql`, `sql/views.sql`, `sql/queries.sql` |
| **Cleaning & loading** | Removes aggregate regions mixed in with countries, nulls, invalid values and duplicates; logs every rejected row by reason | `src/load_db.py` |
| **Data science** | Summary stats, Spearman correlations with p-values, 6 figures | `src/analysis.py` |
| **Machine learning** | Regression + classification, 5 feature-set ablation × 3 models, repeated k-fold CV vs. a dummy baseline, paired significance tests, permutation importance, error analysis (worst-predicted countries, error by region, confusion matrix) | `src/model.py` |
| **Testing** | 6 tests: constraints fire, no duplicates/nulls, views correct, load is idempotent | `tests/test_pipeline.py` |

### Database schema

```
regions(region_id PK, region_name)          income_groups(income_id PK, income_name, income_rank)
        ▲                                             ▲
        │ FK                                          │ FK (nullable = not classified)
countries(iso3 PK, iso2, name, region_id, income_id, capital, latitude, longitude)
        ▲
        │ FK
observations(iso3, indicator_code, year, value)   PK = (iso3, indicator_code, year)
        │ FK
        ▼
indicators(indicator_code PK, short_name, description, unit, category)

load_log(load_id PK, loaded_at, source, table_name, rows_read, rows_loaded, rows_rejected, note)
```

Values are stored **long** (one row per country × indicator × year), so adding
an indicator needs no schema change. `v_features` pivots this into one
analysis-ready row per country.

## How to run (Codebench or any machine with Python 3.9+)

**All data is included**, so no internet access or API key is needed:

* `data/raw/`: the raw World Bank API responses used for the report, plus
  `manifest.json` (source URLs and download time)
* `data/countries.db`: the built SQLite database. It can be opened directly
  with `sqlite3 data/countries.db` or any SQLite viewer, and it is rebuilt by
  step 2 below.

From the project folder:

```bash
pip install -r requirements.txt     # pandas, numpy, scipy, scikit-learn, matplotlib
bash run_all.sh                     # load DB -> analysis -> ML -> tests (~3-5 min)
```

Outputs are written to `results/` (CSV/JSON) and `figures/` (PNG). The
versions used in the report are already included.

* `bash run_all.sh --refresh` re-downloads the latest data from the World Bank API
  (needs internet).
* `run_in_colab.ipynb` runs everything in Google Colab with no local setup.

To query the database yourself:

```bash
sqlite3 data/countries.db "SELECT * FROM v_completeness;"
sqlite3 data/countries.db "SELECT name, population, gdp_per_capita FROM v_features ORDER BY population DESC LIMIT 10;"
```

Or run step by step:

```bash
python3 src/fetch_data.py      # download from api.worldbank.org -> data/raw/
python3 src/load_db.py         # build data/countries.db
python3 src/analysis.py        # results/query_*.csv, correlations, figures 1-6
python3 src/model.py           # ML experiments, figures 7-8, results/summary.json
python3 tests/test_pipeline.py # tests
```

`./run_all.sh --sample` runs everything offline on synthetic data (for testing
only, not for results).

## Repository layout

```
src/        Python pipeline (config, fetch, load, analysis, model, plot style)
sql/        schema.sql, views.sql, queries.sql
data/raw/   raw API responses + manifest.json (source URLs, fetch time)
results/    CSV/JSON outputs of every query and experiment
figures/    charts used in the report
tests/      data-layer tests
```

## Data source

World Bank, *World Development Indicators*, via the Indicators API v2
(<https://datahelpdesk.worldbank.org/knowledgebase/articles/889392>). Licensed CC BY 4.0.
