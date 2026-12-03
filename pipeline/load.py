"""Clean the raw CSV and load it into SQLite."""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "sql" / "schema.sql"


def clean_row(raw: dict[str, str]) -> tuple | None:
    """Turn one raw CSV row into a table row, or None if it can't be used."""
    request_id = (raw.get("servicerequestnumber") or "").strip()
    request_type = (raw.get("webintakeservicerequests") or "").strip()
    created = (raw.get("createddate") or "").strip()
    if not request_id or not request_type or len(created) < 19:
        return None

    def text(key: str) -> str | None:
        value = (raw.get(key) or "").strip()
        return value or None

    district_raw = text("councildistrict")
    district = int(district_raw) if district_raw and district_raw.isdigit() and 1 <= int(district_raw) <= 7 else None
    zipcode = text("zipcode")
    if zipcode:
        zipcode = zipcode[:5] if len(zipcode) >= 5 and zipcode[:5].isdigit() else None
    neighborhood = text("community_reporting_area")

    return (
        request_id,
        request_type,
        text("departmentname"),
        created[:19],  # drop fractional seconds: 2026-01-02T03:04:05
        text("methodreceivedname"),
        text("servicerequeststatusname"),
        zipcode,
        district,
        neighborhood.title() if neighborhood else None,
    )


def load(csv_path: Path, db_path: Path) -> tuple[int, int]:
    """Rebuild db_path from csv_path. Returns (rows loaded, rows skipped)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.unlink(missing_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    loaded = skipped = 0
    with csv_path.open(newline="", encoding="utf-8") as f:
        batch = []
        for raw in csv.DictReader(f):
            row = clean_row(raw)
            if row is None:
                skipped += 1
                continue
            batch.append(row)
        # INSERT OR IGNORE drops duplicate request ids that can appear across API pages.
        before = con.total_changes
        con.executemany("INSERT OR IGNORE INTO requests VALUES (?,?,?,?,?,?,?,?,?)", batch)
        loaded = con.total_changes - before
        skipped += len(batch) - loaded
    con.execute("INSERT INTO load_stats VALUES (?, ?)", (loaded, skipped))
    con.commit()
    con.close()
    return loaded, skipped
