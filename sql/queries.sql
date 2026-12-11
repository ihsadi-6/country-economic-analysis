-- Analysis queries. src/analysis.py runs each one and saves the result to
-- results/query_<name>.csv. Each query starts with a "-- name: ..." line.

-- name: largest_by_population
-- Are the most populous countries also the richest?
SELECT name, region_name, ROUND(population / 1e6, 1) AS population_millions,
       ROUND(gdp_per_capita) AS gdp_per_capita_usd, income_id
FROM v_features
WHERE population IS NOT NULL
ORDER BY population DESC
LIMIT 10;

-- name: largest_by_land_area
SELECT name, region_name, ROUND(land_area_km2) AS land_area_km2,
       ROUND(gdp_per_capita) AS gdp_per_capita_usd, income_id
FROM v_features
WHERE land_area_km2 IS NOT NULL
ORDER BY land_area_km2 DESC
LIMIT 10;

-- name: richest_per_capita
SELECT name, region_name, ROUND(population / 1e6, 2) AS population_millions,
       ROUND(land_area_km2) AS land_area_km2, ROUND(gdp_per_capita) AS gdp_per_capita_usd
FROM v_features
WHERE gdp_per_capita IS NOT NULL
ORDER BY gdp_per_capita DESC
LIMIT 10;

-- name: gdp_by_population_quintile
-- Split countries into 5 equal-sized groups by population (window function
-- NTILE) and compare wealth across groups.
WITH ranked AS (
    SELECT name, population, gdp_per_capita, gdp_total,
           NTILE(5) OVER (ORDER BY population) AS pop_quintile
    FROM v_features
    WHERE population IS NOT NULL AND gdp_per_capita IS NOT NULL
)
SELECT pop_quintile,
       COUNT(*)                              AS n_countries,
       ROUND(MIN(population) / 1e6, 2)       AS min_pop_millions,
       ROUND(MAX(population) / 1e6, 2)       AS max_pop_millions,
       ROUND(AVG(gdp_per_capita))            AS avg_gdp_per_capita,
       ROUND(MIN(gdp_per_capita))            AS min_gdp_per_capita,
       ROUND(MAX(gdp_per_capita))            AS max_gdp_per_capita,
       ROUND(SUM(gdp_total) / 1e12, 2)       AS total_gdp_trillions
FROM ranked
GROUP BY pop_quintile
ORDER BY pop_quintile;

-- name: income_group_profile
-- Average size and development indicators per World Bank income group.
SELECT income_id, COUNT(*) AS n_countries,
       ROUND(AVG(population) / 1e6, 1)  AS avg_pop_millions,
       ROUND(AVG(land_area_km2))        AS avg_land_km2,
       ROUND(AVG(pop_density), 1)       AS avg_density,
       ROUND(AVG(life_expectancy), 1)   AS avg_life_exp,
       ROUND(AVG(urban_pct), 1)         AS avg_urban_pct,
       ROUND(AVG(internet_pct), 1)      AS avg_internet_pct
FROM v_features
WHERE income_id IS NOT NULL
GROUP BY income_id, income_rank
ORDER BY income_rank;

-- name: region_summary
SELECT region_name, COUNT(*) AS n_countries,
       ROUND(SUM(population) / 1e9, 2)  AS population_billions,
       -- only count population of countries that also report total GDP
       ROUND(SUM(gdp_total) / SUM(CASE WHEN gdp_total IS NOT NULL THEN population END))
                                        AS pop_weighted_gdp_per_capita,
       ROUND(AVG(gdp_per_capita))       AS avg_country_gdp_per_capita
FROM v_features
GROUP BY region_name
ORDER BY pop_weighted_gdp_per_capita DESC;

-- name: small_but_rich
-- Countries under 2 million people that are high income.
SELECT name, region_name, ROUND(population / 1e6, 2) AS population_millions,
       ROUND(gdp_per_capita) AS gdp_per_capita_usd
FROM v_features
WHERE population < 2e6 AND income_id = 'HIC'
ORDER BY gdp_per_capita DESC;

-- name: gdp_growth_2015_latest
-- Uses the raw long table + self-join: change in GDP per capita since 2015.
SELECT c.name,
       ROUND(o15.value) AS gdp_pc_2015,
       ROUND(l.value)   AS gdp_pc_latest,
       l.year           AS latest_year,
       ROUND(100.0 * (l.value - o15.value) / o15.value, 1) AS pct_change
FROM observations o15
JOIN v_latest l  ON l.iso3 = o15.iso3 AND l.indicator_code = o15.indicator_code
JOIN countries c ON c.iso3 = o15.iso3
WHERE o15.indicator_code = 'NY.GDP.PCAP.CD' AND o15.year = 2015 AND l.year > 2015
ORDER BY pct_change DESC
LIMIT 15;
