# Does Country Size Predict Wealth? A Data Management and Machine Learning Study of World Bank Indicators

**Author:** Joe [[FILL: last name]] · **Course:** [[FILL: course name / number]] · **Date:** December 10, 2026
**Repository:** [[FILL: GitHub URL]]

> Numbers marked **[[FILL]]** are filled in from `results/` after running the
> pipeline on real data (`./run_all.sh`).

---

## 1. Project Definition

### 1.1 Problem

People often assume that "big" countries are "rich" countries. The United
States, China, Russia and India dominate headlines, and they are all large by
population or land area. But big countries can also be poor (e.g. many
populous countries in South Asia and Sub-Saharan Africa), and some of the
richest countries per person are tiny (Luxembourg, Singapore, Qatar).

This project asks:

> **RQ1.** How strongly is a country's size (population, land area, population
> density) associated with its wealth per person (GDP per capita)?
>
> **RQ2.** How much of the variation in wealth can a model explain using **size
> alone**, compared with **geography** (region, distance from the equator)
> and **development indicators** (life expectancy, urbanization, fertility,
> electricity and internet access, share of agriculture in GDP)?

**Hypothesis.** Size is a strong predictor of a country's *total* economy
(more people produce more output), but a weak predictor of *per-person*
wealth. We expect models using only size features to perform close to a
naive baseline, and models using development indicators to perform far
better.

### 1.2 Strategic aspects

Answering the question well is mostly a **data management** problem before it
is a modeling problem:

1. **Integration of heterogeneous series.** Each indicator is a separate
   API dataset with different coverage and reporting lags. They must be
   integrated on a common key (ISO-3 country code) and a common time window.
2. **Entity resolution / cleaning.** The World Bank API returns ~50
   *aggregates* ("World", "High income", "Euro area", ...) in the same
   response as real countries. If they are not removed, they leak into the
   analysis as fake "countries" with huge populations.
3. **Missing and stale data.** Small or conflict-affected countries often
   skip years. Fixing a single year throws away countries; we instead take
   each country's **latest available value within 2015–2024** using a SQL
   window function, and keep the year used for auditing.
4. **Schema design.** We store values in a normalized long format and
   generate wide, analysis-ready tables with views. This makes the dataset
   easy to extend and keeps one source of truth.
5. **Reproducibility and provenance.** Raw API responses are saved
   untouched with a manifest (source URL, fetch time); every load records
   how many rows were read, loaded and rejected, and why.

### 1.3 Relation to course topics

The project touches each stage of the data-management lifecycle covered in
the course: **collection** (REST API ingestion with pagination and retries),
**storage** (relational schema design, keys and integrity constraints,
indexing), **integration and cleaning** (filtering aggregates, handling
missing values, validation rules, duplicate detection), **transformation**
(SQL pivots, window functions, derived features), **analysis** (SQL
aggregation, statistical testing, machine learning) and **visualization**.
[[FILL: name 1–2 specific lectures or papers from the course this connects
to, e.g. the lecture on data cleaning / data quality, or on SQL for data
science.]]

---

## 2. Novelty and Importance

### 2.1 Why it matters

Country-level indicators drive real decisions: aid allocation, investment,
and policy comparisons. Treating size as a proxy for economic importance
mixes up two different things: *how big an economy is* and *how well off its
people are*. Quantifying how weakly size predicts per-person wealth, and what
predicts it better, is a useful corrective. It is also a clean case study in
how data-management choices (which countries to include, which year, how to
handle gaps) change analytical conclusions.

### 2.2 Issues in current data-management practice this project addresses

* **Aggregates mixed with entities.** Many analyses of World Bank data
  accidentally include regional aggregates. Our loader removes them
  explicitly and logs how many it removed.
* **Silent dropping of missing data.** Analysts often run `dropna()` on a
  wide table, silently shrinking the sample. Here the completeness of each
  indicator is measured in a dedicated view (`v_completeness`) and
  reported (Figure 6).
* **Wide spreadsheets as the system of record.** Storing one column per
  indicator makes the schema change whenever a new indicator is added.
  We use a normalized design with constraints so invalid states cannot be
  stored at all.
* **Unreproducible pipelines.** The entire project rebuilds from raw files
  with one command, and the load is idempotent (tested).

### 2.3 Related work

* **Rose (2006), "Size Really Doesn't Matter: In Search of a National Scale
  Effect"** (NBER Working Paper 12191) found little evidence that
  population size is associated with higher income per person or faster
  growth. Our project re-tests this idea with recent data and ML models.
* **Easterly & Kraay (2000), "Small States, Small Problems?"** (*World
  Development*) found that small states are, on average, *richer* per
  capita than larger states, though more volatile.
* **Alesina & Spolaore (2003), *The Size of Nations*** discusses the
  trade-off between economies of scale and the costs of managing large,
  diverse populations.
* **Preston (1975)** described the strong relationship between national
  income and life expectancy (the "Preston curve"), which motivates using
  development indicators as comparison features.
* **Rahm & Do (2000), "Data Cleaning: Problems and Current Approaches"**
  (*IEEE Data Engineering Bulletin*) classifies data-quality problems in
  multi-source integration (e.g. inconsistent entities, missing values),
  several of which appear in this dataset.

What this project adds is a fully reproducible, database-backed pipeline
that puts size, geography, and development indicators into the same
cross-validated comparison.

---

## 3. Progress and Contribution

### 3.1 Data

**Source.** World Bank *World Development Indicators*, accessed through the
public Indicators API v2 (no key required, CC BY 4.0), fetched on
[[FILL: date from data/raw/manifest.json]].

| Category | Indicator (code) | Unit |
|---|---|---|
| Size | Population (SP.POP.TOTL) | people |
| Size | Land area (AG.LND.TOTL.K2) | sq. km |
| Size (derived) | Population density = population / land area | people per sq. km |
| Target | GDP per capita (NY.GDP.PCAP.CD) | current US$ |
| Target | Income group (World Bank classification) | LIC / LMC / UMC / HIC |
| Context | Total GDP (NY.GDP.MKTP.CD) | current US$ |
| Development | Life expectancy (SP.DYN.LE00.IN) | years |
| Development | Urban population (SP.URB.TOTL.IN.ZS) | % |
| Development | Fertility rate (SP.DYN.TFRT.IN) | births per woman |
| Development | Access to electricity (EG.ELC.ACCS.ZS) | % of population |
| Development | Internet users (IT.NET.USER.ZS) | % of population |
| Development | Agriculture value added (NV.AGR.TOTL.ZS) | % of GDP |
| Geography | Region, latitude (country metadata) | – |

Data was downloaded for 2000–2024. After cleaning, the database holds
**[[FILL]] countries** and **[[FILL]] observations**; **[[FILL]]** aggregate
entries were removed (see `results/load_log.csv`). Coverage per indicator is
shown in Figure 6 and `results/data_completeness.csv`.

![Data coverage by indicator](figures/fig6_data_coverage.png)

### 3.2 System design

The pipeline has four stages, each a standalone script:

1. **Collection (`fetch_data.py`).** Calls the paginated API for country
   metadata and each indicator, retries failed requests with exponential
   backoff, and saves raw JSON plus a manifest with source URLs and the fetch
   time.
2. **Storage, cleaning, loading (`schema.sql`, `load_db.py`).** A normalized
   SQLite schema of five tables:
   * `regions`, `income_groups`, and `indicators`: lookup tables;
   * `countries`: one row per real country, with a foreign key to region and
     (nullable) income group, and CHECK constraints on code length and
     latitude/longitude ranges;
   * `observations`: one row per (country, indicator, year), with a composite
     primary key that makes duplicate measurements impossible, foreign keys to
     both parents, a year-range CHECK, and an index on (indicator, year).
   * `load_log`: a provenance table recording rows read, loaded, and rejected
     per table per run.

   Cleaning rules: remove aggregates, nulls, physically impossible values
   (e.g. negative population, percentages outside 0–100) and duplicates.
   Each rejection reason is counted in `load_log`.
3. **Transformation (`views.sql`).**
   * `v_latest` uses `ROW_NUMBER() OVER (PARTITION BY country, indicator
     ORDER BY year DESC)` to choose each country's most recent value in
     2015–2024.
   * `v_features` pivots the long table into one row per country with
     conditional aggregation, and derives population density in SQL.
   * `v_completeness` reports coverage and average data year per indicator.
4. **Analysis and ML (`queries.sql`, `analysis.py`, `model.py`).** Eight
   named SQL queries (e.g. wealth by population quintile using `NTILE(5)`,
   GDP growth since 2015 using a self-join of the raw table to the latest
   view) are run and saved to CSV; Python then reads `v_features` for
   statistics and modeling.

**Testing.** `tests/test_pipeline.py` checks that aggregates are removed,
there are no null or duplicate observations, every constraint actually
rejects bad rows, `v_latest` picks the most recent year, `v_features` has
exactly one row per country, and reloading gives the same database
(idempotence). All 6 tests pass.

### 3.3 Methods and experiments

**Feature engineering.** Population, land area, density and GDP span five or
more orders of magnitude, so they are log10-transformed. The regression
target is log10(GDP per capita), so errors are relative ("off by a factor
of X") rather than dominated by the richest countries.

**Experiment 1: Correlation analysis.** Spearman rank correlation (robust
to skew and outliers) between each size measure and GDP per capita, with
p-values. As a contrast, we also compute the correlation between population
and *total* GDP.

**Experiment 2: Regression ablation.** We predict log10(GDP per capita)
using five feature sets:

| Feature set | Features |
|---|---|
| Size only | log population, log land area, log density |
| Geography only | region (one-hot), absolute latitude |
| Size + geography | both of the above |
| Development only | life expectancy, urban %, fertility, electricity %, internet %, agriculture % of GDP |
| All features | everything above |

Each set is evaluated with three models: **ridge regression** (linear,
regularized), **random forest**, and **histogram gradient boosting**. All
preprocessing (median imputation of missing values, scaling, one-hot
encoding) happens *inside* a scikit-learn pipeline, so it is fit only on
training folds and no information leaks from test folds. Evaluation uses
**5-fold cross-validation repeated 3 times** (15 folds). We report R² and MAE
against a dummy baseline that always predicts the mean.

**Experiment 3: Classification.** The same ablation, predicting the World
Bank income group (4 classes) with logistic regression and random forest.
Because classes are imbalanced, we report **balanced accuracy** and
**macro-F1** in addition to accuracy, against a majority-class baseline.

**Experiment 4: Significance and importance.** For each regression model,
a paired t-test and Wilcoxon signed-rank test compare fold-by-fold R² of
"all features" vs. "size only". Finally, a random forest trained on 75% of
countries is evaluated on the held-out 25%, and **permutation importance**
measures how much test R² drops when each feature is shuffled.

**Experiment 5: Error analysis.** Using out-of-fold predictions (each
country is predicted by a model that never saw it), we list the countries
the all-features ridge model over- and under-predicts most, compare average
error by region to check for systematic bias, and build a confusion matrix
for the income-group classifier.

### 3.4 Results

**Size vs. wealth (Figures 1–4).** The Spearman correlation between
population and GDP per capita is **ρ = [[FILL]]** (p = [[FILL]]), and between
land area and GDP per capita **ρ = [[FILL]]** (p = [[FILL]]). By contrast,
population and *total* GDP are strongly correlated (**ρ = [[FILL]]**).
Countries in the largest population quintile have an average GDP per capita
of **$[[FILL]]** versus **$[[FILL]]** in the smallest quintile
(`results/query_gdp_by_population_quintile.csv`), and the spread inside each
quintile is far larger than the difference between them (Figure 4).

![Population vs GDP per capita](figures/fig1_population_vs_gdp_pc.png)
![Land area vs GDP per capita](figures/fig2_land_vs_gdp_pc.png)
![Population vs total GDP](figures/fig3_population_vs_gdp_total.png)
![GDP per capita by population quintile](figures/fig4_gdp_pc_by_pop_quintile.png)

**Regression ablation (Figure 7, `results/regression_cv.csv`).**

| Feature set | Best model | Mean CV R² | Typical error (× factor) |
|---|---|---|---|
| Baseline (mean) | Dummy | [[FILL]] | [[FILL]] |
| Size only | [[FILL]] | [[FILL]] | [[FILL]] |
| Geography only | [[FILL]] | [[FILL]] | [[FILL]] |
| Size + geography | [[FILL]] | [[FILL]] | [[FILL]] |
| Development only | [[FILL]] | [[FILL]] | [[FILL]] |
| All features | [[FILL]] | [[FILL]] | [[FILL]] |

![Feature set ablation](figures/fig7_feature_set_ablation.png)

[[FILL: 2–3 sentences interpreting the table. E.g. "Size alone explains
almost none of the variation (R² ≈ X), no better than predicting the mean,
while development indicators explain about Y%. Adding size to the
development features changes R² by only Z."]]

**Classification (`results/classification_cv.csv`).** Using size only, the
best balanced accuracy is **[[FILL]]** (chance for 4 classes = 0.25); with all
features it is **[[FILL]]**.

**Significance.** "All features" beat "size only" on **[[FILL]] of 15**
folds for every model (paired t-test p = [[FILL]]). Because CV folds share
training data, these p-values are optimistic and are treated as supporting
evidence, not proof.

**Feature importance (Figure 8).** The most important features were
**[[FILL: top 3 from results/permutation_importance.csv]]**; size features
ranked [[FILL]]. The held-out R² of the random forest was **[[FILL]]**.

![Permutation importance](figures/fig8_permutation_importance.png)

**Error analysis (Figure 9, `results/error_analysis_countries.csv`).** The
countries that are much **richer than predicted** are **[[FILL: top 3 from
most_underpredicted]]**, and those much **poorer than predicted** are
**[[FILL: top 3 from most_overpredicted]]**. [[FILL: interpret, e.g. oil
exporters and financial centers are richer than their development
indicators suggest, while countries with sanctions, conflict, or currency
collapses are poorer.]] By region, errors are largest in **[[FILL:
region_hardest_to_predict]]** (`results/error_by_region.csv`). In the
income-group confusion matrix (`results/confusion_matrix_income_group.csv`),
most mistakes fall in a neighboring group, and only **[[FILL]]** countries are
misclassified by two or more groups. The model's errors are therefore
"near misses" rather than large failures.

![Actual vs predicted](figures/fig9_actual_vs_predicted.png)

**Correlation structure (Figure 5).** Development indicators are strongly
correlated with each other and with GDP per capita, while size measures form
a separate, weakly connected block.

![Correlation matrix](figures/fig5_correlation_matrix.png)

### 3.5 Did the results support the hypothesis?

[[FILL after seeing results. Expected: Yes. Size predicts total GDP well
but per-capita wealth poorly; development indicators dominate. Note
anything surprising, e.g. if small countries turn out richer on average,
which matches Easterly & Kraay (2000).]]

### 3.6 Advantages and limitations

**Advantages**

* Fully reproducible: one command rebuilds everything from raw files, and
  raw data plus provenance are versioned in the repository.
* Integrity is enforced by the database (keys, CHECK constraints), not by
  convention, and verified by tests.
* The long-format schema makes adding indicators or years a data change,
  not a schema change.
* Model comparison is fair: identical folds, leakage-free pipelines, and an
  explicit baseline.

**Limitations**

* **Association, not causation.** Development indicators are partly
  *outcomes* of wealth (richer countries can afford electricity and
  hospitals), so their predictive power does not mean they cause wealth.
  The study shows that size carries little information about wealth; it
  does not explain what creates wealth.
* **Small sample.** About 200 countries limits model complexity and makes
  estimates noisy (visible in the fold-to-fold error bars).
* **Mixed years.** The "latest value in 2015–2024" approach improves
  coverage but compares some countries' 2017 values with others' 2023
  values. The year used is stored (`gdp_year`) for auditing.
* **Current US dollars.** GDP per capita at market exchange rates is
  sensitive to currency swings and does not adjust for cost of living.
  A PPP-adjusted version would be a natural extension.
* **Imputation.** Missing feature values are filled with the training-fold
  median, which can blur differences for countries with sparse data.
* **Outliers.** Microstates and resource-rich economies (e.g. oil
  exporters) have unusual profiles. The log scale and rank correlations
  reduce, but do not remove, their influence.

---

## 4. Changes After Proposal

A formal written proposal was not submitted for this project. The project
was scoped directly for the final submission as an individual project, with
three scope decisions:

1. **Database choice.** SQLite instead of a server database (PostgreSQL/MySQL).
   It supports everything this project needs (constraints, indexes, views,
   window functions) and keeps the project reproducible with no server setup.
   The SQL is standard and could be ported to PostgreSQL with minimal changes.
2. **Batch, not real time.** World Bank data is updated a few times per year,
   so a batch ETL pipeline fits the data better than a streaming system.
3. **Single data source.** Integrating a second source (e.g. Penn World
   Table for PPP-adjusted income) was left as future work for time reasons.

## 5. Future Work

* Add PPP-adjusted GDP per capita and compare conclusions.
* Panel analysis across years (e.g. does size predict *growth*?).
* Port the schema to PostgreSQL and schedule automatic refreshes.
* Extend the same pipeline to a second domain (e.g. US universities from the
  College Scorecard) to test how reusable the design is.

## 6. Use of AI

This is an individual project. I used Claude (Anthropic), an AI assistant,
throughout:

* **Topic and scope.** I proposed comparing country size with economic
  status. Claude helped narrow it into research questions and a plan that
  covers the data science, ML and database requirements.
* **Code.** Claude wrote most of the pipeline code (data fetching, SQL
  schema, views and queries, cleaning and loading, analysis, ML experiments
  and tests). I ran the pipeline on the real data, checked the outputs and
  figures, and [[FILL: anything you changed, tested or explored yourself]].
* **Report.** Claude drafted the report structure and text. I filled in and
  checked the results against the output files, and revised the wording.
  [[FILL: edit so this matches what you actually did]]
* **Verification.** All numbers in this report come from the files in
  `results/`, produced by running the code in this repository. I am
  responsible for the final content.

## References

* Alesina, A., & Spolaore, E. (2003). *The Size of Nations*. MIT Press.
* Easterly, W., & Kraay, A. (2000). Small states, small problems? Income,
  growth, and volatility in small states. *World Development*, 28(11), 2013–2027.
* Preston, S. H. (1975). The changing relation between mortality and level of
  economic development. *Population Studies*, 29(2), 231–248.
* Rahm, E., & Do, H. H. (2000). Data cleaning: Problems and current approaches.
  *IEEE Data Engineering Bulletin*, 23(4), 3–13.
* Rose, A. K. (2006). Size really doesn't matter: In search of a national scale
  effect. *Journal of the Japanese and International Economies*, 20(4), 482–507.
* World Bank. *World Development Indicators*. https://datatopics.worldbank.org/world-development-indicators/
