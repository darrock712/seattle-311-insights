# Seattle Service Requests

[![ci](https://github.com/darrock712/seattle-311-insights/actions/workflows/ci.yml/badge.svg)](https://github.com/darrock712/seattle-311-insights/actions/workflows/ci.yml)
[![publish](https://github.com/darrock712/seattle-311-insights/actions/workflows/publish.yml/badge.svg)](https://github.com/darrock712/seattle-311-insights/actions/workflows/publish.yml)

**Live dashboard: https://darrock712.github.io/seattle-311-insights/**

An end-to-end data analytics project: **Python ETL → SQLite → SQL analysis → interactive dashboard**, tested with pytest and rebuilt every Monday by GitHub Actions.

What do Seattle residents report to the city through 311 (its non-emergency service line), where, and when? The pipeline pulls a year of the City of Seattle's public [Customer Service Requests](https://data.seattle.gov/Community-and-Culture/Customer-Service-Requests/5ngg-rpne) (Find It, Fix It) data, about **325,000 requests**, cleans and loads it into SQLite, answers the questions in plain SQL, and publishes a dashboard with written findings.

<img src="docs/report.jpg" alt="The dashboard: sidebar, snapshot ring, at-a-glance numbers and request themes" width="700">

**Skills shown:** SQL (CTEs, window functions with moving frames, views, conditional aggregation) · anomaly detection · data quality checks · Python data cleaning and validation · REST API extraction with paging · automated testing · CI/CD and scheduled refresh · data storytelling and data-quality reporting.

## What it shows

- **A data-backed review of [UrbanNa](https://github.com/darrock712/UrbanNa)**, a city-issue reporting app I co-built: a SQL classifier ([`themes.sql`](sql/queries/themes.sql)) groups the city's ~40 request types into six themes and compares them with what UrbanNa was designed for, then turns each finding into a product recommendation
- **Key findings** in plain language, each computed from the query results (no hand-typed numbers)
- **Interactive explorer:** filter by council district and request type; the KPI tiles, monthly trend and breakdown chart update together, bars are clickable to cross-filter, and the filtered view is kept in the URL so it can be shared
- The 10 most reported problems, their share of all requests and how many are still open
- Requests per City Council district, with each district's most common problem
- A weekday-by-hour heat map of when requests arrive
- **Unusual last week:** spikes by request type and district, found by comparing the last full week with the 12 before it ([`anomalies.sql`](sql/queries/anomalies.sql))
- How people report: the Find It, Fix It app, web, phone, email
- A data-quality section: rows skipped while loading and missing fields
- **Excel / Power BI export:** a pivot-ready CSV (month × theme × request type × district × channel × status, ~10k rows) built by [`powerbi_monthly.sql`](sql/exports/powerbi_monthly.sql) and linked from the dashboard
- Every chart links to the SQL file behind it

## How it works

```
data.seattle.gov (Socrata API, CSV pages of 50k rows)
        │  pipeline/fetch.py
        ▼
data/requests.csv ──► pipeline/load.py ──► data/seattle311.db (SQLite)
                      clean + validate      sql/schema.sql: table, indexes, status view
                                                  │
                                                  ▼  pipeline/checks.py: stop here if the data looks wrong
                                                  │
                                                  ▼  sql/queries/*.sql
                                            pipeline/report.py ──► site/index.html + data.json
```

- **SQL does the analysis.** Every number on the page comes from a file in [`sql/queries/`](sql/queries): aggregates, a CTE with a `ROW_NUMBER()` window function for each district's top problem, a view that folds the city's ten status values into open / transferred / closed.
- **Cleaning is explicit and tested.** Rows without an id, type or valid timestamp are skipped and counted; duplicate ids across API pages are dropped; ZIP+4 is cut to 5 digits; council districts outside 1 to 7 become unknown.
- **Bad data doesn't get published.** [`checks.py`](pipeline/checks.py) stops the build when the download is cut short or stale, too many rows are skipped or incomplete, or the city adds a status the SQL would miscount as closed. The last good page stays online.
- **No dependencies at runtime.** Python standard library only (`urllib`, `csv`, `sqlite3`, `html`). Charts are inline SVG, and every value is HTML-escaped. The explorer is a small vanilla-JS file (`pipeline/explore.js`) that reads a pre-aggregated cube (type × district × month) from [`explore.sql`](sql/queries/explore.sql), so the page stays fast without shipping 325,000 rows.
- **44 pytest tests** run against a small fixture CSV with known answers, including bad rows, duplicates, ties and an empty database. The download step is tested with a fake API.

## Run it yourself

Needs Python 3.10+.

```bash
python -m pipeline                 # download a year of data (~50 MB, about a minute), build site/
python -m http.server -d site      # open http://localhost:8000
```

Tests:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Options: `python -m pipeline --days 90` for a smaller window, `--skip-fetch` to rebuild from the CSV you already have, `--skip-checks` to build even if the data checks fail. A free Socrata app token in `SOCRATA_APP_TOKEN` (see `.env.example`) raises the API rate limit but isn't required.

## A note on the data

"Still open" means the request is not closed *in this dataset*. Some departments track the actual work in their own systems, so a request can stay "Reported" here after it's fixed. Potholes are the clearest case: almost all of them look open. The report says so rather than presenting it as a backlog.

## License

Code: MIT. Data: City of Seattle, public domain.
