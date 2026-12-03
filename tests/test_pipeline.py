import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

from pipeline import fetch, load, report

FIXTURE = Path(__file__).parent / "fixtures" / "sample.csv"


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "test.db"
    load.load(FIXTURE, path)
    return path


@pytest.fixture()
def results(db):
    return report.run_queries(db)


# --- cleaning -----------------------------------------------------------------

def test_load_counts_rows_and_skips_bad_and_duplicate_rows(tmp_path):
    loaded, skipped = load.load(FIXTURE, tmp_path / "t.db")
    assert loaded == 10
    assert skipped == 4  # missing id, missing type, bad date, one duplicate id


def test_clean_row_normalises_fields():
    row = load.clean_row({
        "servicerequestnumber": " 26-1 ", "webintakeservicerequests": "Pothole",
        "createddate": "2026-02-10T09:15:00.000", "zipcode": "98118-1234",
        "councildistrict": "2", "community_reporting_area": "COLUMBIA CITY",
    })
    assert row[0] == "26-1"
    assert row[3] == "2026-02-10T09:15:00"
    assert row[6] == "98118"
    assert row[7] == 2
    assert row[8] == "Columbia City"


@pytest.mark.parametrize("district,zipcode", [("9", "9810"), ("", ""), ("abc", "WA")])
def test_clean_row_drops_invalid_district_and_zip(district, zipcode):
    row = load.clean_row({"servicerequestnumber": "1", "webintakeservicerequests": "X",
                          "createddate": "2026-01-01T00:00:00", "councildistrict": district, "zipcode": zipcode})
    assert row[6] is None and row[7] is None


def test_status_view_buckets(db):
    con = sqlite3.connect(db)
    got = dict(con.execute("SELECT status_group, COUNT(*) FROM requests_v GROUP BY status_group"))
    assert got == {"closed": 6, "open": 3, "transferred": 1}


# --- SQL queries ----------------------------------------------------------------

def test_summary(results):
    s = results["summary"][0]
    assert s["total_requests"] == 10
    assert s["pct_open"] == 30.0
    assert s["first_request"] == "2026-01-05T09:15:00"
    assert s["request_types"] == 4


def test_top_types(results):
    top = results["top_types"]
    assert [r["request_type"] for r in top][:2] == ["Graffiti", "Pothole"]
    assert top[0] == {"request_type": "Graffiti", "requests": 4, "pct_of_all": 40.0, "pct_open": 50.0}


def test_monthly(results):
    assert results["monthly"] == [
        {"month": "2026-01", "requests": 4},
        {"month": "2026-02", "requests": 4},
    ]  # 2026-03 is the latest month, so it counts as in progress


def test_districts_exclude_unknown_and_pick_top_type(results):
    rows = {r["district"]: r for r in results["districts"]}
    assert set(rows) == {2, 3, 4, 6}
    assert results["districts"][0]["district"] == 3
    assert rows[3]["top_type"] == "Abandoned Vehicle/72hr Parking Ordinance"
    assert rows[3]["top_type_requests"] == 2


def test_channels(results):
    assert results["channels"][0] == {"channel": "Find It Fix It Apps", "requests": 6, "pct_of_all": 60.0}
    assert sum(r["requests"] for r in results["channels"]) == 10


def test_weekday_hour(results):
    cells = {(r["weekday"], r["hour"]): r["requests"] for r in results["weekday_hour"]}
    assert cells[(1, 9)] == 2  # two Monday 09:xx requests on 2026-01-05


def test_data_quality(results):
    q = results["data_quality"][0]
    assert q["rows_skipped"] == 4 and q["rows_loaded"] == 10
    assert q["pct_no_district"] == 20.0   # row 8 (blank) and row 12 (district 9)
    assert q["pct_no_zipcode"] == 20.0    # row 8 (blank) and row 12 (4 digits)
    assert q["pct_no_neighborhood"] == 10.0
    assert q["pct_no_channel"] == 0.0


# --- report ---------------------------------------------------------------------

def test_render_contains_numbers_and_escapes(results):
    results["top_types"][0]["request_type"] = "<script>alert(1)</script>"
    page = report.render(results, generated=datetime(2026, 3, 4, tzinfo=timezone.utc))
    assert "<script>alert" not in page
    assert "&lt;script&gt;" in page
    assert "30.0%" in page and "60.0%" in page
    assert "Generated 2026-03-04" in page
    assert "Data quality" in page and "4 raw rows were skipped" in page


def test_write_site(db, tmp_path):
    page = report.write_site(db, tmp_path / "site")
    assert page.exists()
    assert (tmp_path / "site" / "style.css").exists()
    assert (tmp_path / "site" / "og.png").stat().st_size > 1000
    assert 'og:image" content="https://darrock712.github.io/seattle-311-insights/og.png"' in page.read_text()
    assert (tmp_path / "site" / "data.json").read_text().startswith("{")


def test_render_handles_empty_database(tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text(FIXTURE.read_text().splitlines()[0] + "\n")
    load.load(empty, tmp_path / "e.db")
    results = report.run_queries(tmp_path / "e.db")
    assert "No data." in report.render(results)


# --- fetch ----------------------------------------------------------------------

def test_build_url_filters_by_date_and_pages():
    q = parse_qs(urlparse(fetch.build_url(date(2026, 1, 1), offset=50_000)).query)
    assert q["$where"] == ["createddate >= '2026-01-01T00:00:00'"]
    assert q["$offset"] == ["50000"]
    assert q["$select"][0].split(",") == fetch.FIELDS


def test_fetch_pages_until_short_page(tmp_path, monkeypatch):
    header = ",".join(fetch.FIELDS)
    pages = [header + "\n" + "\n".join(f"{i},T,D,2026-01-01T00:00:00,M,Closed,98101,1,A" for i in range(3)),
             header + "\n" + "1,T,D,2026-01-01T00:00:00,M,Closed,98101,1,A"]
    calls = []
    monkeypatch.setattr(fetch, "PAGE_SIZE", 3)
    monkeypatch.setattr(fetch, "_get", lambda url: (calls.append(url), pages[len(calls) - 1])[1])
    rows = fetch.fetch(tmp_path / "out.csv", days=30, today=date(2026, 2, 1))
    assert rows == 4 and len(calls) == 2
    assert "2026-01-01T00:00:00" in parse_qs(urlparse(calls[0]).query)["$where"][0]  # 30 days back, from the 1st
    assert (tmp_path / "out.csv").read_text().splitlines()[0] == header
