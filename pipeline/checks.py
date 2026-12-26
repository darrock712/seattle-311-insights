"""Checks on freshly loaded data. If any fails the build stops, so the last good page stays online."""
from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

MIN_ROWS_PER_DAY = 400  # a normal day has about 900; a cut-off download falls well below this
MAX_AGE_DAYS = 10  # the city adds to the dataset daily and this runs weekly
MAX_SKIPPED_PCT = 2.0
MAX_MISSING_PCT = {"district": 10.0, "zipcode": 10.0, "neighborhood": 10.0, "channel": 5.0}

# requests_v files any status it doesn't know under "closed", so a new one must be sorted out by hand.
KNOWN_STATUSES = {
    "Reported", "Open", "New", "Duplicate (Open)", "Transferred to Other Dept",
    "Closed", "Duplicate (Closed)", "Closed as Duplicate", "Closed -Incomplete Information", "Canceled",
}


class DataCheckError(Exception):
    pass


def problems(db_path: Path, days: int, today: date | None = None) -> list[str]:
    """Everything wrong with the data, in plain words. An empty list means it is fit to publish."""
    today = today or date.today()
    con = sqlite3.connect(db_path)
    try:
        rows, last = con.execute("SELECT COUNT(*), MAX(created_at) FROM requests").fetchone()
        if not rows:
            return ["no rows were loaded"]
        out = []
        if rows < days * MIN_ROWS_PER_DAY:
            out.append(f"only {rows:,} rows for {days} days; expected at least {days * MIN_ROWS_PER_DAY:,}")

        newest = datetime.fromisoformat(last).date()
        if newest < today - timedelta(days=MAX_AGE_DAYS):
            out.append(f"the newest request is from {newest}, more than {MAX_AGE_DAYS} days ago")
        if newest > today + timedelta(days=1):
            out.append(f"the newest request is dated in the future: {newest}")

        skipped = con.execute("SELECT COALESCE(SUM(skipped), 0) FROM load_stats").fetchone()[0]
        pct = 100 * skipped / (rows + skipped)
        if pct > MAX_SKIPPED_PCT:
            out.append(f"{pct:.1f}% of rows were skipped while loading (limit {MAX_SKIPPED_PCT}%)")

        for column, limit in MAX_MISSING_PCT.items():
            pct = 100 * con.execute(f"SELECT AVG({column} IS NULL) FROM requests").fetchone()[0]
            if pct > limit:
                out.append(f"{column} is missing in {pct:.1f}% of rows (limit {limit}%)")

        statuses = {s for (s,) in con.execute("SELECT DISTINCT status FROM requests WHERE status IS NOT NULL")}
        if new := sorted(statuses - KNOWN_STATUSES):
            out.append(f"unknown status {', '.join(map(repr, new))}: add it to requests_v in sql/schema.sql and to KNOWN_STATUSES")
        return out
    finally:
        con.close()


def check(db_path: Path, days: int, today: date | None = None) -> None:
    if found := problems(db_path, days, today):
        raise DataCheckError("Not publishing:\n" + "\n".join(f"  - {p}" for p in found))
