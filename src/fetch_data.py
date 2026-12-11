"""Step 1 - Data collection.

Downloads country metadata and each indicator in config.INDICATORS from the
World Bank Indicators API (no key needed) and saves the raw JSON responses
to data/raw/. Raw files are kept untouched so the load step is reproducible.

Usage:
    python src/fetch_data.py            # real data from api.worldbank.org
    python src/fetch_data.py --sample   # synthetic offline data (testing only)
"""
import argparse
import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from config import END_YEAR, INDICATORS, RAW_DIR, START_YEAR

BASE = "https://api.worldbank.org/v2"


def get_json(url, retries=4):
    """GET a URL and parse JSON, retrying with exponential backoff."""
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # network error, timeout, bad JSON
            wait = 2 ** attempt
            print(f"  ! {exc} - retrying in {wait}s")
            if "CERTIFICATE_VERIFY_FAILED" in str(exc):
                print("    macOS tip: run 'Install Certificates.command' in your "
                      "Applications/Python 3.x folder, then try again.")
            time.sleep(wait)
    raise RuntimeError(f"Failed after {retries} attempts: {url}")


def fetch_all_pages(path, **params):
    """The API is paginated: response = [metadata, rows]. Collect every page."""
    params = {"format": "json", "per_page": 20000, **params}
    rows, page = [], 1
    while True:
        params["page"] = page
        url = f"{BASE}/{path}?{urllib.parse.urlencode(params)}"
        payload = get_json(url)
        if not isinstance(payload, list) or len(payload) < 2:
            raise RuntimeError(f"API error for {url}: {payload}")
        meta, data = payload
        rows.extend(data or [])
        if page >= int(meta.get("pages", 1)):
            return rows, url
        page += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true",
                    help="write synthetic data instead of calling the API")
    args = ap.parse_args()
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    if args.sample:
        from make_sample_data import write_sample
        write_sample(RAW_DIR)
        print(f"Wrote SYNTHETIC sample data to {RAW_DIR} (do not report these results)")
        return

    manifest = {"source": "World Bank Indicators API",
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "files": {}}

    print("Fetching country metadata ...")
    countries, url = fetch_all_pages("country")
    (RAW_DIR / "countries.json").write_text(json.dumps(countries))
    manifest["files"]["countries.json"] = {"url": url, "rows": len(countries)}
    print(f"  {len(countries)} rows")

    for code, (short, *_rest) in INDICATORS.items():
        print(f"Fetching {code} ({short}) ...")
        try:
            rows, url = fetch_all_pages(f"country/all/indicator/{code}",
                                        date=f"{START_YEAR}:{END_YEAR}")
        except RuntimeError as exc:
            print(f"  ! skipped: {exc}")
            continue
        fname = f"indicator_{code}.json"
        (RAW_DIR / fname).write_text(json.dumps(rows))
        manifest["files"][fname] = {"url": url, "rows": len(rows)}
        print(f"  {len(rows)} rows")

    (RAW_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print("Done. Raw files are in", RAW_DIR)


if __name__ == "__main__":
    main()
