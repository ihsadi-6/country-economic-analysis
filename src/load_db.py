"""Step 2 - Cleaning, validation and loading into SQLite.

Reads the raw JSON in data/raw/, cleans it, and loads it into the
normalized schema in sql/schema.sql. Then creates the views in
sql/views.sql. Every run rebuilds the database from scratch, so the
load is idempotent (running it twice gives the same database).

Cleaning rules (each rejected row is counted in the load_log table):
  * Drop World Bank "aggregates" (World, High income, Euro area ...) that are
    mixed in with real countries in the API response.
  * Drop null values (missing data is represented by a missing row).
  * Drop impossible values (negative population/area/GDP, percentages
    outside 0-100).
  * Drop observations whose country is not in the countries table.
"""
import json
import sqlite3
from datetime import datetime, timezone

from config import DB_PATH, INCOME_GROUPS, INDICATORS, RAW_DIR, SQL_DIR

PERCENT_INDICATORS = {"SP.URB.TOTL.IN.ZS", "EG.ELC.ACCS.ZS", "IT.NET.USER.ZS", "NV.AGR.TOTL.ZS"}
POSITIVE_INDICATORS = {"SP.POP.TOTL", "AG.LND.TOTL.K2", "NY.GDP.PCAP.CD", "NY.GDP.MKTP.CD",
                       "SP.DYN.LE00.IN", "SP.DYN.TFRT.IN"}


def to_float(s):
    try:
        return float(s) if s not in (None, "") else None
    except ValueError:
        return None


def is_valid(code, value):
    if value is None:
        return False
    if code in PERCENT_INDICATORS:
        return 0 <= value <= 100
    if code in POSITIVE_INDICATORS:
        return value > 0
    return True


def log(con, source, table, read, loaded, note=""):
    con.execute("INSERT INTO load_log (loaded_at, source, table_name, rows_read, rows_loaded,"
                " rows_rejected, note) VALUES (?,?,?,?,?,?,?)",
                (datetime.now(timezone.utc).isoformat(), source, table, read, loaded,
                 read - loaded, note))


def build(raw_dir=RAW_DIR, db_path=DB_PATH, verbose=True):
    say = print if verbose else (lambda *a, **k: None)
    manifest = json.loads((raw_dir / "manifest.json").read_text())
    source = manifest["source"]
    if "SYNTHETIC" in source:
        say("WARNING: loading SYNTHETIC sample data - results are not real.")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((SQL_DIR / "schema.sql").read_text())

    # --- lookup tables -------------------------------------------------
    con.executemany("INSERT INTO income_groups VALUES (?,?,?)",
                    [(k, name, rank) for k, (name, rank) in INCOME_GROUPS.items()])
    con.executemany("INSERT INTO indicators VALUES (?,?,?,?,?)",
                    [(code, *meta) for code, meta in INDICATORS.items()])

    # --- countries -----------------------------------------------------
    raw_countries = json.loads((raw_dir / "countries.json").read_text())
    real = [c for c in raw_countries if c["region"]["value"].strip() != "Aggregates"]
    regions = sorted({(c["region"]["id"], c["region"]["value"].strip()) for c in real})
    con.executemany("INSERT INTO regions VALUES (?,?)", regions)
    rows = []
    for c in real:
        income = c["incomeLevel"]["id"]
        rows.append((c["id"], c.get("iso2Code"), c["name"].strip(), c["region"]["id"],
                     income if income in INCOME_GROUPS else None,  # 'INX' = not classified
                     (c.get("capitalCity") or "").strip() or None,
                     to_float(c.get("latitude")), to_float(c.get("longitude"))))
    con.executemany("INSERT INTO countries VALUES (?,?,?,?,?,?,?,?)", rows)
    log(con, source, "countries", len(raw_countries), len(rows),
        f"{len(raw_countries) - len(rows)} aggregates removed")
    say(f"countries: kept {len(rows)} of {len(raw_countries)} (aggregates removed)")
    country_ids = {r[0] for r in rows}

    # --- observations --------------------------------------------------
    for code in INDICATORS:
        path = raw_dir / f"indicator_{code}.json"
        if not path.exists():
            say(f"{code}: no raw file, skipped")
            continue
        raw = json.loads(path.read_text())
        seen, obs, n_null, n_agg, n_bad, n_dup = set(), [], 0, 0, 0, 0
        for r in raw:
            iso3, year, value = r.get("countryiso3code"), int(r["date"]), to_float(r.get("value"))
            if iso3 not in country_ids:
                n_agg += 1
            elif value is None:
                n_null += 1
            elif not is_valid(code, value):
                n_bad += 1
            elif (iso3, year) in seen:
                n_dup += 1
            else:
                seen.add((iso3, year))
                obs.append((iso3, code, year, value))
        con.executemany("INSERT INTO observations VALUES (?,?,?,?)", obs)
        note = f"aggregates={n_agg}, nulls={n_null}, invalid={n_bad}, duplicates={n_dup}"
        log(con, source, f"observations:{code}", len(raw), len(obs), note)
        say(f"{code:18s} loaded {len(obs):5d} of {len(raw):5d}  ({note})")

    con.executescript((SQL_DIR / "views.sql").read_text())
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
    say(f"Database ready: {db_path} ({n} observations)")
    return con


if __name__ == "__main__":
    build().close()
