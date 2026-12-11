-- Normalized schema for World Bank country indicators (SQLite).
--
-- Design: indicator values are stored in a "long" table (one row per
-- country x indicator x year) instead of one wide column per indicator.
-- Adding a new indicator is then a new row in `indicators`, not a schema
-- change. Wide, analysis-ready tables are produced by views (views.sql).

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS observations;
DROP TABLE IF EXISTS countries;
DROP TABLE IF EXISTS indicators;
DROP TABLE IF EXISTS regions;
DROP TABLE IF EXISTS income_groups;
DROP TABLE IF EXISTS load_log;

CREATE TABLE regions (
    region_id   TEXT PRIMARY KEY,                 -- e.g. 'EAS'
    region_name TEXT NOT NULL UNIQUE              -- e.g. 'East Asia & Pacific'
);

CREATE TABLE income_groups (
    income_id   TEXT PRIMARY KEY,                 -- LIC, LMC, UMC, HIC
    income_name TEXT NOT NULL UNIQUE,
    income_rank INTEGER NOT NULL UNIQUE CHECK (income_rank BETWEEN 1 AND 4)
);

CREATE TABLE countries (
    iso3        TEXT PRIMARY KEY CHECK (length(iso3) = 3),
    iso2        TEXT,
    name        TEXT NOT NULL,
    region_id   TEXT NOT NULL REFERENCES regions(region_id),
    income_id   TEXT REFERENCES income_groups(income_id),   -- NULL = not classified
    capital     TEXT,
    latitude    REAL CHECK (latitude  BETWEEN -90  AND 90),
    longitude   REAL CHECK (longitude BETWEEN -180 AND 180)
);

CREATE TABLE indicators (
    indicator_code TEXT PRIMARY KEY,              -- e.g. 'SP.POP.TOTL'
    short_name     TEXT NOT NULL UNIQUE,          -- e.g. 'population'
    description    TEXT NOT NULL,
    unit           TEXT,
    category       TEXT NOT NULL CHECK (category IN ('size', 'economy', 'development'))
);

CREATE TABLE observations (
    iso3           TEXT    NOT NULL REFERENCES countries(iso3) ON DELETE CASCADE,
    indicator_code TEXT    NOT NULL REFERENCES indicators(indicator_code),
    year           INTEGER NOT NULL CHECK (year BETWEEN 1960 AND 2100),
    value          REAL    NOT NULL,              -- missing data = no row (sparse)
    PRIMARY KEY (iso3, indicator_code, year)      -- no duplicate measurements
);

-- Most queries filter by indicator and year ("latest value of X");
-- the primary key already covers lookups by country.
CREATE INDEX idx_obs_indicator_year ON observations (indicator_code, year);

-- Data provenance / quality log: one row per table per load run.
CREATE TABLE load_log (
    load_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    loaded_at     TEXT NOT NULL,
    source        TEXT NOT NULL,
    table_name    TEXT NOT NULL,
    rows_read     INTEGER NOT NULL,
    rows_loaded   INTEGER NOT NULL,
    rows_rejected INTEGER NOT NULL,
    note          TEXT
);
