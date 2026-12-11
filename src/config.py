"""Shared settings: file locations and the list of World Bank indicators we use."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "countries.db"
SQL_DIR = ROOT / "sql"
RESULTS_DIR = ROOT / "results"
FIG_DIR = ROOT / "figures"

# Years to download, and the window used when picking each country's
# "latest available" value (see sql/views.sql -> v_latest).
START_YEAR, END_YEAR = 2000, 2024
LATEST_WINDOW = (2015, 2024)

# code -> (short_name, description, unit, category)
# category: 'size' = how big a country is, 'economy' = what we try to predict,
# 'development' = structural/social indicators we compare against size.
INDICATORS = {
    "SP.POP.TOTL":       ("population",        "Population, total",                         "people",       "size"),
    "AG.LND.TOTL.K2":    ("land_area_km2",     "Land area",                                 "sq. km",       "size"),
    "NY.GDP.PCAP.CD":    ("gdp_per_capita",    "GDP per capita",                            "current US$",  "economy"),
    "NY.GDP.MKTP.CD":    ("gdp_total",         "GDP, total",                                "current US$",  "economy"),
    "SP.DYN.LE00.IN":    ("life_expectancy",   "Life expectancy at birth",                  "years",        "development"),
    "SP.URB.TOTL.IN.ZS": ("urban_pct",         "Urban population",                          "% of total",   "development"),
    "SP.DYN.TFRT.IN":    ("fertility_rate",    "Fertility rate",                            "births/woman", "development"),
    "EG.ELC.ACCS.ZS":    ("electricity_pct",   "Access to electricity",                     "% of pop.",    "development"),
    "IT.NET.USER.ZS":    ("internet_pct",      "Individuals using the Internet",            "% of pop.",    "development"),
    "NV.AGR.TOTL.ZS":    ("agriculture_pct",   "Agriculture, forestry, fishing value added", "% of GDP",    "development"),
}

INCOME_GROUPS = {  # World Bank income classification, ordered low -> high
    "LIC": ("Low income", 1),
    "LMC": ("Lower middle income", 2),
    "UMC": ("Upper middle income", 3),
    "HIC": ("High income", 4),
}
