import sqlite3
from datetime import date, timedelta

import pytest

from pipeline import __main__ as cli
from pipeline import checks, load, report

TODAY = date(2026, 6, 30)


def build(path, rows, skipped=0):
    """rows: (created_at, type, district, count) or (..., {column: value})."""
    con = sqlite3.connect(path)
    con.executescript(load.SCHEMA.read_text(encoding="utf-8"))
    n = 0
    for created, kind, district, count, *extra in rows:
        r = {"status": "Closed", "zipcode": "98101", "neighborhood": "X", "channel": "Phone", **(extra[0] if extra else {})}
        for _ in range(count):
            n += 1
            con.execute("INSERT INTO requests VALUES (?,?,?,?,?,?,?,?,?)",
                        (str(n), kind, "D", created, r["channel"], r["status"], r["zipcode"], district, r["neighborhood"]))
    con.execute("INSERT INTO load_stats VALUES (?, ?)", (n, skipped))
    con.commit()
    con.close()
    return path


# --- checks before publishing ---------------------------------------------------

GOOD = ("2026-06-29T10:00:00", "Graffiti", 1, 400)


def test_good_data_passes(tmp_path):
    assert checks.problems(build(tmp_path / "t.db", [GOOD]), days=1, today=TODAY) == []


@pytest.mark.parametrize("rows, skipped, expected", [
    ([], 0, "no rows"),
    ([("2026-06-29T10:00:00", "Graffiti", 1, 399)], 0, "only 399 rows"),
    ([("2026-06-19T10:00:00", "Graffiti", 1, 400)], 0, "more than 10 days ago"),
    ([GOOD, ("2026-07-02T10:00:00", "Graffiti", 1, 1)], 0, "in the future"),
    ([GOOD], 9, "2.2% of rows were skipped"),
    ([GOOD, ("2026-06-29T10:00:00", "Graffiti", None, 50)], 0, "district is missing in 11.1%"),
    ([GOOD, ("2026-06-29T10:00:00", "Graffiti", 1, 1, {"status": "Waiting"})], 0, "unknown status 'Waiting'"),
])
def test_each_problem_is_caught_alone(tmp_path, rows, skipped, expected):
    found = checks.problems(build(tmp_path / "t.db", rows, skipped), days=1, today=TODAY)
    assert len(found) == 1 and expected in found[0]


def test_every_open_or_transferred_status_in_the_sql_view_is_known():
    view = load.SCHEMA.read_text(encoding="utf-8").split("AS status_group")[0]
    assert all(f"'{s}'" in view or s.startswith(("Closed", "Canceled", "Duplicate (Closed)")) for s in checks.KNOWN_STATUSES)


def test_a_failed_check_leaves_the_site_alone(tmp_path, monkeypatch):
    raw = tmp_path / "r.csv"
    raw.write_text((cli.ROOT / "tests" / "fixtures" / "sample.csv").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(cli, "RAW", raw)
    monkeypatch.setattr(cli, "DB", tmp_path / "t.db")
    monkeypatch.setattr(cli, "SITE", tmp_path / "site")
    monkeypatch.setattr("sys.argv", ["pipeline", "--skip-fetch"])
    with pytest.raises(SystemExit, match="Not publishing"):
        cli.main()
    assert not (tmp_path / "site").exists()
    monkeypatch.setattr("sys.argv", ["pipeline", "--skip-fetch", "--skip-checks"])
    cli.main()
    assert (tmp_path / "site" / "index.html").exists()


# --- anomalies.sql ----------------------------------------------------------------

MONDAY = date(2026, 1, 5)


def weeks(counts, kind="Pothole", district=2):
    """One batch of requests per week, on the Wednesday."""
    return [(f"{MONDAY + timedelta(weeks=i, days=2)}T12:00:00", kind, district, n) for i, n in enumerate(counts) if n]


def spikes(tmp_path, rows):
    return report.run_queries(build(tmp_path / "t.db", rows))["anomalies"]


STEADY = [10, 12] * 6  # mean 11, standard deviation 1


def test_finds_a_spike_in_the_last_full_week(tmp_path):
    # The first and last weeks are partial, so the 40 is the last full week.
    assert spikes(tmp_path, weeks([1, *STEADY, 40, 3])) == [{
        "week": "2026-04-06", "request_type": "Pothole", "district": 2, "requests": 40, "usual": 11.0, "times_usual": 3.6}]


def test_ignores_normal_weeks_small_counts_and_old_spikes(tmp_path):
    rows = weeks([1, *STEADY, 13, 3]) + weeks([1, *[1, 2] * 6, 19, 1], "Graffiti") + weeks([1, *STEADY[:-1], 60, 11, 3], "Litter")
    assert spikes(tmp_path, rows) == []


def test_weeks_with_no_requests_count_as_zero(tmp_path):
    # 20 in one earlier week and none in the other 11: the usual is 20 / 12, not 20.
    rows = weeks([1, *STEADY, 11, 3]) + weeks([0, 20, *[0] * 11, 25, 0], "Snow and Ice")
    found = spikes(tmp_path, rows)
    assert [(r["request_type"], r["usual"]) for r in found] == [("Snow and Ice", 1.7)]


def test_a_type_never_seen_before_is_a_spike(tmp_path):
    found = spikes(tmp_path, weeks([1, *STEADY, 11, 3]) + weeks([*[0] * 13, 30, 0], "Flood"))
    assert [(r["request_type"], r["times_usual"]) for r in found] == [("Flood", None)]
    assert "new" in report.unusual(found)


def test_needs_twelve_weeks_of_history(tmp_path):
    assert spikes(tmp_path, weeks([1, *STEADY[:8], 90, 3])) == []


def test_unusual_section_says_when_there_is_nothing(tmp_path):
    assert "No spikes" in report.unusual([])
