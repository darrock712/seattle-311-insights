"""Download Seattle Customer Service Requests (Find It, Fix It) from data.seattle.gov as CSV.

Uses the public Socrata API. An app token is optional; set SOCRATA_APP_TOKEN for higher rate limits.
"""
from __future__ import annotations

import csv
import io
import os
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

DATASET_URL = "https://data.seattle.gov/resource/5ngg-rpne.csv"
FIELDS = [
    "servicerequestnumber",
    "webintakeservicerequests",
    "departmentname",
    "createddate",
    "methodreceivedname",
    "servicerequeststatusname",
    "zipcode",
    "councildistrict",
    "community_reporting_area",
]
PAGE_SIZE = 50_000


def build_url(since: date, offset: int, limit: int = PAGE_SIZE) -> str:
    params = {
        "$select": ",".join(FIELDS),
        "$where": f"createddate >= '{since.isoformat()}T00:00:00'",
        "$order": "servicerequestnumber",
        "$limit": str(limit),
        "$offset": str(offset),
    }
    return DATASET_URL + "?" + urllib.parse.urlencode(params)


def _get(url: str, retries: int = 3) -> str:
    headers = {"User-Agent": "seattle-311-insights"}
    token = os.environ.get("SOCRATA_APP_TOKEN")
    if token:
        headers["X-App-Token"] = token
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as r:
                return r.read().decode("utf-8")
        except OSError:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt * 5)
    raise RuntimeError("unreachable")


def fetch(out_path: Path, days: int = 365, today: date | None = None) -> int:
    """Write the last `days` days of requests to out_path. Returns the number of rows."""
    # Start on the 1st so the first month in the report is complete.
    since = ((today or date.today()) - timedelta(days=days)).replace(day=1)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = 0
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        offset = 0
        while True:
            page = list(csv.reader(io.StringIO(_get(build_url(since, offset)))))[1:]  # drop header
            writer.writerows(page)
            rows += len(page)
            print(f"  fetched {rows:,} rows")
            if len(page) < PAGE_SIZE:
                return rows
            offset += PAGE_SIZE
