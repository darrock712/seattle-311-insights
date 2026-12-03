"""Run the SQL files against the database and write a static HTML report."""
from __future__ import annotations

import html
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUERIES = ROOT / "sql" / "queries"
SITE_URL = "https://darrock712.github.io/seattle-311-insights/"
WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def run_queries(db_path: Path) -> dict[str, list[dict]]:
    """Run every sql/queries/*.sql file. Returns {query name: list of row dicts}."""
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        return {
            path.stem: [dict(row) for row in con.execute(path.read_text(encoding="utf-8"))]
            for path in sorted(QUERIES.glob("*.sql"))
        }
    finally:
        con.close()


def esc(value: object) -> str:
    return html.escape(str(value))


def bar_chart(rows: list[dict], label: str, value: str, width: int = 640) -> str:
    """Horizontal bar chart as inline SVG."""
    if not rows:
        return "<p>No data.</p>"
    top = max(r[value] for r in rows) or 1
    bar_h, gap, label_w = 22, 8, 270
    height = len(rows) * (bar_h + gap)
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{esc(label)} by {esc(value)}">']
    for i, r in enumerate(rows):
        y = i * (bar_h + gap)
        w = max(2, (width - label_w - 70) * r[value] / top)
        parts.append(
            f'<text x="{label_w - 8}" y="{y + 15}" text-anchor="end">{esc(r[label])}</text>'
            f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" rx="3"><title>{esc(r[label])}: {r[value]:,}</title></rect>'
            f'<text x="{label_w + w + 6:.1f}" y="{y + 15}">{r[value]:,}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def column_chart(rows: list[dict], label: str, value: str, width: int = 640, height: int = 220) -> str:
    """Vertical column chart as inline SVG (used for the monthly trend)."""
    if not rows:
        return "<p>No data.</p>"
    top = max(r[value] for r in rows) or 1
    plot_h = height - 40
    step = width / len(rows)
    parts = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{esc(value)} per {esc(label)}">']
    for i, r in enumerate(rows):
        h = max(2, plot_h * r[value] / top)
        x = i * step + step * 0.15
        parts.append(
            f'<rect x="{x:.1f}" y="{plot_h - h + 10:.1f}" width="{step * 0.7:.1f}" height="{h:.1f}" rx="2">'
            f'<title>{esc(r[label])}: {r[value]:,}</title></rect>'
            f'<text x="{x + step * 0.35:.1f}" y="{height - 8}" text-anchor="middle" class="small">{esc(str(r[label])[2:])}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def heatmap(rows: list[dict]) -> str:
    """Day-of-week by hour grid; darker cells mean more requests."""
    grid = {(r["weekday"], r["hour"]): r["requests"] for r in rows}
    top = max(grid.values(), default=1)
    cell, left, topm = 24, 40, 18
    parts = [f'<svg viewBox="0 0 {left + 24 * cell} {topm + 7 * cell}" role="img" aria-label="Requests by weekday and hour">']
    for h in range(0, 24, 3):
        parts.append(f'<text x="{left + h * cell + 2}" y="12" class="small">{h:02d}</text>')
    for d in range(7):
        parts.append(f'<text x="{left - 6}" y="{topm + d * cell + 16}" text-anchor="end" class="small">{WEEKDAYS[d]}</text>')
        for h in range(24):
            n = grid.get((d, h), 0)
            parts.append(
                f'<rect class="heat" x="{left + h * cell}" y="{topm + d * cell}" width="{cell - 2}" height="{cell - 2}"'
                f' fill-opacity="{0.06 + 0.94 * n / top:.2f}"><title>{WEEKDAYS[d]} {h:02d}:00: {n:,}</title></rect>'
            )
    parts.append("</svg>")
    return "".join(parts)


def table(rows: list[dict], columns: list[tuple[str, str]]) -> str:
    head = "".join(f"<th>{esc(title)}</th>" for _, title in columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{esc(f'{r[key]:,}' if isinstance(r[key], int) else r[key])}</td>" for key, _ in columns) + "</tr>"
        for r in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def render(results: dict[str, list[dict]], generated: datetime | None = None) -> str:
    s = dict(results["summary"][0])
    s["first_request"] = s["first_request"] or "n/a"
    s["last_request"] = s["last_request"] or "n/a"
    s["pct_open"] = s["pct_open"] or 0
    generated = generated or datetime.now(timezone.utc)
    top = results["top_types"]
    busiest = max(results["weekday_hour"], key=lambda r: r["requests"], default=None)
    busiest_text = f"{WEEKDAYS[busiest['weekday']]} around {busiest['hour']:02d}:00" if busiest else "n/a"
    app_share = next((c["pct_of_all"] for c in results["channels"] if c["channel"].startswith("Find It")), None)
    districts = [dict(r, district=f"District {r['district']}") for r in results["districts"]]
    q = results["data_quality"][0]
    quality = [
        {"field": "Council district", "pct": q["pct_no_district"] or 0},
        {"field": "ZIP code", "pct": q["pct_no_zipcode"] or 0},
        {"field": "Neighborhood", "pct": q["pct_no_neighborhood"] or 0},
        {"field": "Channel", "pct": q["pct_no_channel"] or 0},
    ]

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Seattle 311 Insights</title>
<meta name="description" content="What Seattle residents report to the city: {s['total_requests']:,} Find It, Fix It requests analyzed with SQL.">
<meta property="og:title" content="Seattle 311 Insights">
<meta property="og:description" content="A year of Seattle service requests ({s['total_requests']:,}), analyzed in SQL and refreshed weekly.">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE_URL}">
<meta property="og:image" content="{SITE_URL}og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%231f6f8b'/%3E%3Crect x='7' y='17' width='4' height='8' fill='white'/%3E%3Crect x='14' y='11' width='4' height='14' fill='white'/%3E%3Crect x='21' y='6' width='4' height='19' fill='white'/%3E%3C/svg%3E">
<link rel="stylesheet" href="style.css">
</head>
<body>
<main>
<header>
  <h1>Seattle 311 Insights</h1>
  <p class="lede">What Seattle residents reported to the city between <b>{esc(s['first_request'][:10])}</b> and <b>{esc(s['last_request'][:10])}</b>,
  from the city's open <a href="https://data.seattle.gov/Community-and-Culture/Customer-Service-Requests/5ngg-rpne">Customer Service Requests</a> data.
  Refreshed weekly by a Python + SQLite pipeline. <a href="https://github.com/darrock712/seattle-311-insights">Source and SQL on GitHub</a>.</p>
</header>

<section class="tiles">
  <div class="tile"><span class="big">{s['total_requests']:,}</span><span>requests</span></div>
  <div class="tile"><span class="big">{s['pct_open']}%</span><span>still open</span></div>
  <div class="tile"><span class="big">{esc(top[0]['request_type']) if top else 'n/a'}</span><span>most reported</span></div>
  <div class="tile"><span class="big">{app_share if app_share is not None else 'n/a'}%</span><span>came in through the Find It, Fix It app</span></div>
</section>

<section>
  <h2>Top 10 request types</h2>
  {bar_chart(top, 'request_type', 'requests')}
  {table(top, [('request_type', 'Type'), ('requests', 'Requests'), ('pct_of_all', '% of all'), ('pct_open', '% still open')])}
</section>

<section>
  <h2>Requests per month</h2>
  <p class="note">Complete months only.</p>
  {column_chart(results['monthly'], 'month', 'requests')}
</section>

<section>
  <h2>By council district</h2>
  {bar_chart(districts, 'district', 'requests')}
  {table(districts, [('district', 'District'), ('requests', 'Requests'), ('top_type', 'Most common type'), ('top_type_requests', 'Count')])}
</section>

<section>
  <h2>When requests arrive</h2>
  <p>Busiest hour of the week: <b>{busiest_text}</b>.</p>
  {heatmap(results['weekday_hour'])}
</section>

<section>
  <h2>How people report</h2>
  {table(results['channels'], [('channel', 'Channel'), ('requests', 'Requests'), ('pct_of_all', '% of all')])}
</section>

<section>
  <h2>Data quality</h2>
  <p>{q['rows_skipped'] or 0:,} raw rows were skipped while loading (no id, no type, a bad timestamp, or a duplicate id). Of the {q['rows_loaded']:,} rows kept:</p>
  {table(quality, [('field', 'Field'), ('pct', '% missing')])}
</section>

<footer>
  <p>Generated {generated:%Y-%m-%d %H:%M} UTC. Data: City of Seattle, public domain. "Still open" counts the statuses Reported, Open, New and Duplicate (Open).
  Some departments track the actual work in their own systems, so a request can stay "Reported" here after it is fixed (potholes are the clearest case); read "% still open" as "not closed in this dataset".
  Every number on this page comes from a SQL file in <code>sql/queries/</code>.</p>
</footer>
</main>
</body>
</html>
"""


def write_site(db_path: Path, site_dir: Path) -> Path:
    results = run_queries(db_path)
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "index.html").write_text(render(results), encoding="utf-8")
    (site_dir / "data.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    (site_dir / "style.css").write_text((ROOT / "pipeline" / "style.css").read_text(encoding="utf-8"), encoding="utf-8")
    (site_dir / "og.png").write_bytes((ROOT / "pipeline" / "og.png").read_bytes())
    return site_dir / "index.html"
