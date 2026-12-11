"""Synthetic data in the same JSON shape as the World Bank API.

Used only to test the pipeline offline (python src/fetch_data.py --sample).
Includes deliberate problems the loader must handle: aggregate regions mixed
in with countries, null values, and an unclassified income group.
"""
import json
from datetime import datetime, timezone

import numpy as np

from config import END_YEAR, INDICATORS, START_YEAR

REGIONS = [("EAS", "East Asia & Pacific"), ("ECS", "Europe & Central Asia"),
           ("LCN", "Latin America & Caribbean"), ("MEA", "Middle East & North Africa"),
           ("NAC", "North America"), ("SAS", "South Asia"), ("SSF", "Sub-Saharan Africa")]


def write_sample(raw_dir, n=160, seed=0):
    rng = np.random.default_rng(seed)
    countries, true = [], {}
    for i in range(n):
        iso3 = "X" + chr(65 + i // 26) + chr(65 + i % 26)
        reg = REGIONS[i % len(REGIONS)]
        dev = rng.normal()                                   # latent "development"
        log_pop = rng.normal(6.8, 0.8)
        log_land = log_pop - 1.8 + rng.normal(0, 0.7)
        log_gdppc = 3.8 + 0.55 * dev + 0.03 * (log_pop - 6.8) + rng.normal(0, 0.18)
        inc = ["LIC", "LMC", "UMC", "HIC"][int(np.clip(np.digitize(log_gdppc, [3.0, 3.6, 4.1]), 0, 3))]
        if i == 7:
            inc = "INX"                                      # not classified
        countries.append({
            "id": iso3, "iso2Code": iso3[1:], "name": f"Sampleland {iso3}",
            "region": {"id": reg[0], "value": reg[1]},
            "incomeLevel": {"id": inc, "value": inc},
            "capitalCity": "Capital", "longitude": f"{rng.uniform(-170, 170):.4f}",
            "latitude": f"{rng.uniform(-50, 65):.4f}"})
        true[iso3] = dict(dev=dev, log_pop=log_pop, log_land=log_land, log_gdppc=log_gdppc)
    for agg in ["WLD", "HIC"]:  # aggregates: must be filtered out by the loader
        countries.append({"id": agg, "iso2Code": agg[:2], "name": f"Aggregate {agg}",
                          "region": {"id": "NA", "value": "Aggregates"},
                          "incomeLevel": {"id": "NA", "value": "Aggregates"},
                          "capitalCity": "", "longitude": "", "latitude": ""})

    def value(code, t, year):
        d, drift = t["dev"], (year - 2015) * 0.01
        v = {
            "SP.POP.TOTL": 10 ** (t["log_pop"] + drift),
            "AG.LND.TOTL.K2": 10 ** t["log_land"],
            "NY.GDP.PCAP.CD": 10 ** (t["log_gdppc"] + drift),
            "NY.GDP.MKTP.CD": 10 ** (t["log_gdppc"] + t["log_pop"] + 2 * drift),
            "SP.DYN.LE00.IN": 70 + 6 * d + rng.normal(0, 2),
            "SP.URB.TOTL.IN.ZS": np.clip(55 + 18 * d + rng.normal(0, 10), 5, 100),
            "SP.DYN.TFRT.IN": np.clip(2.6 - 0.9 * d + rng.normal(0, 0.4), 0.8, 7),
            "EG.ELC.ACCS.ZS": np.clip(85 + 25 * d + rng.normal(0, 8), 2, 100),
            "IT.NET.USER.ZS": np.clip(55 + 25 * d + rng.normal(0, 10), 1, 100),
            "NV.AGR.TOTL.ZS": np.clip(10 - 6 * d + rng.normal(0, 3), 0.1, 60),
        }[code]
        return None if rng.random() < 0.08 else float(v)    # ~8% missing

    for code, (short, desc, *_r) in INDICATORS.items():
        rows = []
        for c in countries:
            iso3 = c["id"]
            for year in range(START_YEAR, END_YEAR + 1):
                val = value(code, true[iso3], year) if iso3 in true else 1.0
                rows.append({"indicator": {"id": code, "value": desc},
                             "country": {"id": c["iso2Code"], "value": c["name"]},
                             "countryiso3code": iso3, "date": str(year), "value": val})
        (raw_dir / f"indicator_{code}.json").write_text(json.dumps(rows))
    (raw_dir / "countries.json").write_text(json.dumps(countries))
    (raw_dir / "manifest.json").write_text(json.dumps(
        {"source": "SYNTHETIC SAMPLE (make_sample_data.py)",
         "fetched_at": datetime.now(timezone.utc).isoformat(), "files": {}}, indent=2))
