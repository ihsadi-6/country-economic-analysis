-- Analysis-ready views built on top of the normalized tables.

DROP VIEW IF EXISTS v_latest;
DROP VIEW IF EXISTS v_features;
DROP VIEW IF EXISTS v_completeness;

-- Latest non-missing value per country & indicator within 2015-2024.
-- Countries report with different lags, so "latest available" is more
-- complete than fixing a single year. The year used is kept for auditing.
CREATE VIEW v_latest AS
SELECT iso3, indicator_code, year, value
FROM (
    SELECT o.*,
           ROW_NUMBER() OVER (PARTITION BY iso3, indicator_code
                              ORDER BY year DESC) AS rn
    FROM observations o
    WHERE year BETWEEN 2015 AND 2024
)
WHERE rn = 1;

-- One row per country, one column per indicator (pivot), plus derived
-- features. This is the table the Python analysis and ML code read.
CREATE VIEW v_features AS
SELECT
    c.iso3,
    c.name,
    r.region_name,
    c.income_id,
    ig.income_rank,
    c.latitude,
    ABS(c.latitude)                                                          AS abs_latitude,
    MAX(CASE WHEN l.indicator_code = 'SP.POP.TOTL'       THEN l.value END)  AS population,
    MAX(CASE WHEN l.indicator_code = 'AG.LND.TOTL.K2'    THEN l.value END)  AS land_area_km2,
    MAX(CASE WHEN l.indicator_code = 'NY.GDP.PCAP.CD'    THEN l.value END)  AS gdp_per_capita,
    MAX(CASE WHEN l.indicator_code = 'NY.GDP.MKTP.CD'    THEN l.value END)  AS gdp_total,
    MAX(CASE WHEN l.indicator_code = 'SP.DYN.LE00.IN'    THEN l.value END)  AS life_expectancy,
    MAX(CASE WHEN l.indicator_code = 'SP.URB.TOTL.IN.ZS' THEN l.value END)  AS urban_pct,
    MAX(CASE WHEN l.indicator_code = 'SP.DYN.TFRT.IN'    THEN l.value END)  AS fertility_rate,
    MAX(CASE WHEN l.indicator_code = 'EG.ELC.ACCS.ZS'    THEN l.value END)  AS electricity_pct,
    MAX(CASE WHEN l.indicator_code = 'IT.NET.USER.ZS'    THEN l.value END)  AS internet_pct,
    MAX(CASE WHEN l.indicator_code = 'NV.AGR.TOTL.ZS'    THEN l.value END)  AS agriculture_pct,
    MAX(CASE WHEN l.indicator_code = 'NY.GDP.PCAP.CD'    THEN l.year  END)  AS gdp_year,
    -- derived: people per sq. km (computed here instead of downloaded)
    MAX(CASE WHEN l.indicator_code = 'SP.POP.TOTL'    THEN l.value END) /
    NULLIF(MAX(CASE WHEN l.indicator_code = 'AG.LND.TOTL.K2' THEN l.value END), 0)
                                                                             AS pop_density
FROM countries c
JOIN regions r             ON r.region_id = c.region_id
LEFT JOIN income_groups ig ON ig.income_id = c.income_id
LEFT JOIN v_latest l       ON l.iso3 = c.iso3
GROUP BY c.iso3;

-- Data-quality view: how many countries have a recent value per indicator.
CREATE VIEW v_completeness AS
SELECT
    i.indicator_code,
    i.short_name,
    i.category,
    COUNT(l.iso3)                                                    AS countries_with_value,
    (SELECT COUNT(*) FROM countries)                                 AS total_countries,
    ROUND(100.0 * COUNT(l.iso3) / (SELECT COUNT(*) FROM countries), 1) AS coverage_pct,
    ROUND(AVG(l.year), 1)                                            AS avg_latest_year
FROM indicators i
LEFT JOIN v_latest l ON l.indicator_code = i.indicator_code
GROUP BY i.indicator_code
ORDER BY coverage_pct;
