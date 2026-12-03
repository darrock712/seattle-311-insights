# Seattle 311 Insights

[![ci](https://github.com/darrock712/seattle-311-insights/actions/workflows/ci.yml/badge.svg)](https://github.com/darrock712/seattle-311-insights/actions/workflows/ci.yml)
[![publish](https://github.com/darrock712/seattle-311-insights/actions/workflows/publish.yml/badge.svg)](https://github.com/darrock712/seattle-311-insights/actions/workflows/publish.yml)

**Live report: https://darrock712.github.io/seattle-311-insights/**

What do Seattle residents report to the city, where, and when? This project pulls a year of the City of Seattle's public [Customer Service Requests](https://data.seattle.gov/Community-and-Culture/Customer-Service-Requests/5ngg-rpne) (Find It, Fix It) data, about **325,000 requests**, loads it into SQLite, answers six questions in plain SQL, and publishes the answers as a static web page. GitHub Actions rebuilds it from fresh data every Monday.

<img src="docs/report.jpg" alt="The report: headline numbers and the top 10 request types" width="600">

## What it shows

- The 10 most reported problems, their share of all requests and how many are still open
- Requests per month (complete months only)
- Requests per City Council district, with each district's most common problem
- A weekday-by-hour heat map of when requests arrive
- How people report: the Find It, Fix It app, web, phone, email

## How it works

```
data.seattle.gov (Socrata API, CSV pages of 50k rows)
        │  pipeline/fetch.py
        ▼
data/requests.csv ──► pipeline/load.py ──► data/seattle311.db (SQLite)
                      clean + validate      sql/schema.sql: table, indexes, status view
                                                  │
                                                  ▼  sql/queries/*.sql
                                            pipeline/report.py ──► site/index.html + data.json
```

- **SQL does the analysis.** Every number on the page comes from a file in [`sql/queries/`](sql/queries): aggregates, a CTE with a `ROW_NUMBER()` window function for each district's top problem, a view that folds the city's ten status values into open / transferred / closed.
- **Cleaning is explicit and tested.** Rows without an id, type or valid timestamp are skipped and counted; duplicate ids across API pages are dropped; ZIP+4 is cut to 5 digits; council districts outside 1 to 7 become unknown.
- **No dependencies at runtime.** Python standard library only (`urllib`, `csv`, `sqlite3`, `html`). Charts are inline SVG, and every value is HTML-escaped.
- **17 pytest tests** run against a small fixture CSV with known answers, including bad rows, duplicates and an empty database. The download step is tested with a fake API.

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

Options: `python -m pipeline --days 90` for a smaller window, `--skip-fetch` to rebuild from the CSV you already have. A free Socrata app token in `SOCRATA_APP_TOKEN` (see `.env.example`) raises the API rate limit but isn't required.

## A note on the data

"Still open" means the request is not closed *in this dataset*. Some departments track the actual work in their own systems, so a request can stay "Reported" here after it's fixed. Potholes are the clearest case: almost all of them look open. The report says so rather than presenting it as a backlog.

## License

Code: MIT. Data: City of Seattle, public domain.
