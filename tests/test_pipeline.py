"""Tests for the data-management layer, run on synthetic data in a temp folder.

Run:  python tests/test_pipeline.py      (or: python -m pytest tests/)
"""
import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from load_db import build              # noqa: E402
from make_sample_data import write_sample  # noqa: E402


def make_db(tmp):
    raw = Path(tmp) / "raw"
    raw.mkdir()
    write_sample(raw)
    return build(raw_dir=raw, db_path=Path(tmp) / "test.db", verbose=False)


def test_aggregates_removed():
    with tempfile.TemporaryDirectory() as tmp:
        con = make_db(tmp)
        assert con.execute("SELECT COUNT(*) FROM countries WHERE iso3 IN ('WLD','HIC')").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM countries").fetchone()[0] == 160


def test_no_nulls_or_duplicates():
    with tempfile.TemporaryDirectory() as tmp:
        con = make_db(tmp)
        assert con.execute("SELECT COUNT(*) FROM observations WHERE value IS NULL").fetchone()[0] == 0
        dups = con.execute("SELECT COUNT(*) FROM (SELECT iso3, indicator_code, year FROM observations"
                           " GROUP BY 1,2,3 HAVING COUNT(*) > 1)").fetchone()[0]
        assert dups == 0


def test_constraints_reject_bad_rows():
    with tempfile.TemporaryDirectory() as tmp:
        con = make_db(tmp)
        bad = [
            "INSERT INTO countries (iso3, name, region_id, latitude) VALUES ('ZZZ','Bad','EAS',200)",  # CHECK
            "INSERT INTO countries (iso3, name, region_id) VALUES ('TOOLONG','Bad','EAS')",            # CHECK
            "INSERT INTO countries (iso3, name, region_id) VALUES ('ZZY','Bad','NOPE')",               # FK
            "INSERT INTO observations VALUES ('QQQ','SP.POP.TOTL',2020,1.0)",                          # FK
            "INSERT INTO observations VALUES ('XAA','SP.POP.TOTL',1800,1.0)",                          # CHECK
        ]
        for sql in bad:
            try:
                con.execute(sql)
            except sqlite3.IntegrityError:
                continue
            raise AssertionError(f"constraint did not fire: {sql}")
        # primary key blocks a duplicate measurement
        row = con.execute("SELECT iso3, indicator_code, year FROM observations LIMIT 1").fetchone()
        try:
            con.execute("INSERT INTO observations VALUES (?,?,?,1.0)", row)
            raise AssertionError("duplicate observation accepted")
        except sqlite3.IntegrityError:
            pass


def test_features_view_one_row_per_country():
    with tempfile.TemporaryDirectory() as tmp:
        con = make_db(tmp)
        n_view = con.execute("SELECT COUNT(*) FROM v_features").fetchone()[0]
        n_distinct = con.execute("SELECT COUNT(DISTINCT iso3) FROM v_features").fetchone()[0]
        assert n_view == n_distinct == 160


def test_latest_view_picks_most_recent_year():
    with tempfile.TemporaryDirectory() as tmp:
        con = make_db(tmp)
        mismatch = con.execute("""
            SELECT COUNT(*) FROM v_latest l
            WHERE l.year <> (SELECT MAX(year) FROM observations o
                             WHERE o.iso3 = l.iso3 AND o.indicator_code = l.indicator_code
                               AND o.year BETWEEN 2015 AND 2024)""").fetchone()[0]
        assert mismatch == 0


def test_load_is_idempotent():
    with tempfile.TemporaryDirectory() as tmp:
        raw, db = Path(tmp) / "raw", Path(tmp) / "test.db"
        raw.mkdir()
        write_sample(raw)
        n1 = build(raw, db, verbose=False).execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        n2 = build(raw, db, verbose=False).execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        assert n1 == n2 > 0


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print(f"PASS {t.__name__}")
    print(f"All {len(tests)} tests passed.")
