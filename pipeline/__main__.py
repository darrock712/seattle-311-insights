"""Run the whole pipeline: python -m pipeline [--days 365] [--skip-fetch] [--skip-checks]"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import checks, fetch, load, report

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "requests.csv"
DB = ROOT / "data" / "seattle311.db"
SITE = ROOT / "site"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the Seattle 311 Insights report.")
    parser.add_argument("--days", type=int, default=365, help="how many days of requests to download")
    parser.add_argument("--skip-fetch", action="store_true", help="reuse data/requests.csv")
    parser.add_argument("--skip-checks", action="store_true", help="build the page even if the data looks wrong")
    args = parser.parse_args()

    if not args.skip_fetch:
        print(f"Downloading the last {args.days} days from data.seattle.gov ...")
        fetch.fetch(RAW, days=args.days)
    loaded, skipped = load.load(RAW, DB)
    print(f"Loaded {loaded:,} rows into {DB.name} ({skipped:,} skipped)")
    if not args.skip_checks:
        try:
            checks.check(DB, days=args.days)
        except checks.DataCheckError as err:
            raise SystemExit(str(err))
        print("Data checks passed")
    page = report.write_site(DB, SITE)
    print(f"Wrote {page}")


if __name__ == "__main__":
    main()
