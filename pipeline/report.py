"""Run the SQL files against the database and write a static HTML report."""
from __future__ import annotations

import csv
import hashlib
import html
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUERIES = ROOT / "sql" / "queries"
EXPORTS = ROOT / "sql" / "exports"
EXPORT_CSV = "downloads/seattle311_monthly.csv"
SITE_URL = "https://darrock712.github.io/seattle-311-insights/"
REPO = "https://github.com/darrock712/seattle-311-insights"


def sql_link(query: str) -> str:
    """Small link from a chart heading to the SQL file that produced it."""
    return f'<a class="sql" href="{REPO}/blob/main/sql/queries/{query}.sql">SQL</a>'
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


def sql_link_export() -> str:
    return f'<a class="sql" href="{REPO}/blob/main/sql/exports/powerbi_monthly.sql">SQL</a>'


def esc(value: object) -> str:
    return html.escape(str(value))


def bar_chart(rows: list[dict], label: str, value: str, highlight: str | None = None) -> str:
    """Rounded progress-style bars in HTML. Rows where row[highlight] is truthy get the accent colour."""
    if not rows:
        return "<p>No data.</p>"
    top = max(r[value] for r in rows) or 1
    items = []
    for r in rows:
        cls = "bar focus" if highlight and r.get(highlight) else "bar"
        items.append(
            f'<li class="{cls}" title="{esc(r[label])}: {r[value]:,}"><span class="bl">{esc(r[label])}</span>'
            f'<span class="track"><span class="fill" style="width:{max(1.5, 100 * r[value] / top):.1f}%"></span></span>'
            f'<span class="bv">{r[value]:,}</span></li>'
        )
    return f'<ul class="bars" aria-label="{esc(label)} by {esc(value)}">{"".join(items)}</ul>'


def asset_version() -> str:
    """Short hash of the CSS and JS, added to their URLs so browsers never mix a new page with an old cached file."""
    data = b"".join((ROOT / "pipeline" / n).read_bytes() for n in ("style.css", "explore.js"))
    return hashlib.sha256(data).hexdigest()[:8]


def ring(pct: float, caption: str) -> str:
    """Progress ring (donut) showing one percentage."""
    r, c = 52, 2 * 3.14159 * 52
    return (f'<svg class="ring" width="140" height="140" viewBox="0 0 140 140" role="img" aria-label="{pct}% {esc(caption)}">'
            f'<circle cx="70" cy="70" r="{r}" class="ring-track" fill="none" stroke="#f3efe9" stroke-width="14"/>'
            f'<circle cx="70" cy="70" r="{r}" class="ring-fill" fill="none" stroke="#f2b234" stroke-width="14" stroke-linecap="round" stroke-dasharray="{c * pct / 100:.1f} {c:.1f}" transform="rotate(-90 70 70)"/>'
            f'<text x="70" y="70" text-anchor="middle" class="ring-num">{pct}%</text>'
            f'<text x="70" y="90" text-anchor="middle" class="ring-cap">{esc(caption)}</text></svg>')


def heatmap(rows: list[dict]) -> str:
    """Day-of-week by hour grid of dots; bigger, stronger dots mean more requests."""
    grid = {(r["weekday"], r["hour"]): r["requests"] for r in rows}
    top = max(grid.values(), default=1)
    cell, left, topm = 26, 44, 22
    parts = [f'<svg class="dots" viewBox="0 0 {left + 24 * cell} {topm + 7 * cell}" role="img" aria-label="Requests by weekday and hour">']
    for h in range(0, 24, 3):
        parts.append(f'<text x="{left + h * cell + cell / 2}" y="12" text-anchor="middle" class="small">{h:02d}</text>')
    for d in range(7):
        parts.append(f'<text x="{left - 10}" y="{topm + d * cell + cell / 2 + 4}" text-anchor="end" class="small">{WEEKDAYS[d]}</text>')
        for h in range(24):
            n = grid.get((d, h), 0)
            share = n / top
            parts.append(
                f'<circle class="heat" cx="{left + h * cell + cell / 2}" cy="{topm + d * cell + cell / 2}" r="{3 + 8 * share:.1f}"'
                f' fill-opacity="{0.18 + 0.82 * share:.2f}"><title>{WEEKDAYS[d]} {h:02d}:00: {n:,}</title></circle>'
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


def month_name(month: str) -> str:
    """'2026-03' -> 'March 2026'."""
    return datetime.strptime(month, "%Y-%m").strftime("%B %Y")


def findings(results: dict[str, list[dict]]) -> list[str]:
    """Plain-language takeaways, each computed from the query results (no hand-typed numbers)."""
    out: list[str] = []
    top = results["top_types"]
    if top:
        top3 = round(sum(r["pct_of_all"] for r in top[:3]), 1)
        names = ", ".join(r["request_type"] for r in top[:3])
        out.append(f"Three request types ({names}) made up {top3}% of all requests; "
                   f"{top[0]['request_type']} alone was {top[0]['pct_of_all']}%.")
    districts = results["districts"]
    if districts:
        known = sum(r["requests"] for r in districts) or 1
        d, low = districts[0], districts[-1]
        out.append(f"District {d['district']} filed the most requests ({d['requests']:,}, "
                   f"{100 * d['requests'] / known:.1f}% of those with a known district), "
                   f"{d['requests'] / max(low['requests'], 1):.1f}x District {low['district']}; "
                   f"its most common issue was {d['top_type']}.")
    monthly = results["monthly"]
    hi = max(monthly, key=lambda r: r["requests"], default=None)
    lo = min(monthly, key=lambda r: r["requests"], default=None)
    if hi and lo and hi["requests"] > lo["requests"]:
        out.append(f"The busiest month was {month_name(hi['month'])} ({hi['requests']:,} requests), "
                   f"{100 * (hi['requests'] - lo['requests']) / max(lo['requests'], 1):.0f}% more than "
                   f"the quietest, {month_name(lo['month'])} ({lo['requests']:,}).")
    trends = results.get("trends", [])
    if trends and trends[0]["change"] > 0 and trends[-1]["change"] < 0:
        up, down = trends[0], trends[-1]
        out.append(f"In {month_name(up['month'])}, {up['request_type']} rose the most "
                   f"(+{up['change']:,} on the month before) and {down['request_type']} fell the most "
                   f"({down['change']:,}).")
    app = next((c for c in results["channels"] if c["channel"].startswith("Find It")), None)
    if app:
        out.append(f"{app['pct_of_all']}% of requests came in through the Find It, Fix It app, "
                   "so the app is the main way residents reach the city.")
    if top:
        slow = max(top, key=lambda r: r["pct_open"])
        line = (f"Among the top 10 types, {slow['request_type']} had the highest share not closed "
                f"in this dataset ({slow['pct_open']}%)")
        if slow["pct_open"] >= 50:
            line += ("; a share that high usually means the department closes the work in its own system "
                     "(see the note at the bottom), so treat it as a data-quality flag rather than a backlog")
        out.append(line + ".")
    return out


def unusual(rows: list[dict]) -> str:
    """Last week's spikes as a table, or a line saying there were none."""
    rule = ("A spike is a request type with at least 20 requests in a district, "
            "3 or more standard deviations above its average for the 12 weeks before.")
    if not rows:
        return f'<p>No spikes in the last full week.</p><p class="note">{rule}</p>'
    shown = [dict(r, district=f"District {r['district']}", times="new" if r["times_usual"] is None else f"{r['times_usual']}x") for r in rows[:10]]
    week = datetime.strptime(rows[0]["week"], "%Y-%m-%d")
    return (f"<p>Week of {week:%B} {week.day}, {week.year}:</p>"
            + table(shown, [("request_type", "Type"), ("district", "Where"), ("requests", "Requests"),
                            ("usual", "Usual week"), ("times", "Compared with usual")])
            + f'<p class="note">{rule}</p>')


def urbanna_review(results: dict[str, list[dict]]) -> list[tuple[str, str]]:
    """(finding, recommendation) pairs comparing UrbanNa's design with the real request mix."""
    themes = results.get("themes", [])
    focus = next((t for t in themes if t["urbanna_focus"]), None)
    if not themes or not focus:
        return []
    out: list[tuple[str, str]] = []
    biggest = themes[0]
    outside = round(100 - focus["pct_of_all"], 1)
    lead = (f"{biggest['theme']} is the largest theme ({biggest['pct_of_all']}%). "
            if biggest is not focus else "")
    out.append((
        f"Streets and infrastructure, the problems UrbanNa was designed around, are {focus['pct_of_all']}% of real requests. "
        f"{lead}{outside}% of reports fall outside UrbanNa's focus.",
        "Replace the two report types (Construction, Hazard) with categories that match the real themes, "
        "so most reports have an obvious place to go.",
    ))
    app = next((c for c in results["channels"] if c["channel"].startswith("Find It")), None)
    if app:
        out.append((
            f"{app['pct_of_all']}% of Seattle's requests come in through the city's mobile app.",
            "This supports UrbanNa's mobile-first, GPS-tagged design: put effort into making reporting fast on a phone before building a desktop site.",
        ))
    overall = (results["summary"][0]["pct_open"] or 0) if results.get("summary") else 0
    if focus["pct_open"] > overall:
        out.append((
            f"{focus['pct_open']}% of street and infrastructure requests are not closed in this dataset, "
            f"versus {overall}% overall; some departments close repairs in their own systems (see the note at the bottom).",
            "UrbanNa's report status would need a feed from the department's work-order system, "
            "not just the 311 status, or residents would see fixed problems as still open.",
        ))
    return out


def cube_payload(rows: list[dict]) -> dict:
    """Pack the explore cube compactly: lookup lists plus [type, district, month, requests, open] rows."""
    types = sorted({r["request_type"] for r in rows}, key=lambda t: (t == "Other", t))
    months = sorted({r["month"] for r in rows})
    ti = {t: i for i, t in enumerate(types)}
    mi = {m: i for i, m in enumerate(months)}
    return {
        "types": types,
        "months": months,
        "rows": [[ti[r["request_type"]], r["district"], mi[r["month"]], r["requests"], r["still_open"]] for r in rows],
    }


def script_json(data: object) -> str:
    """JSON that is safe inside a <script> element."""
    return json.dumps(data, separators=(",", ":")).replace("</", "<\\/")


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
<title>Seattle Service Requests: a data analytics dashboard</title>
<meta name="description" content="What Seattle residents report to the city: {s['total_requests']:,} Find It, Fix It requests analyzed with SQL.">
<meta property="og:title" content="Seattle Service Requests">
<meta property="og:description" content="A year of Seattle service requests ({s['total_requests']:,}), analyzed in SQL and refreshed weekly.">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE_URL}">
<meta property="og:image" content="{SITE_URL}og.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%231f6f8b'/%3E%3Crect x='7' y='17' width='4' height='8' fill='white'/%3E%3Crect x='14' y='11' width='4' height='14' fill='white'/%3E%3Crect x='21' y='6' width='4' height='19' fill='white'/%3E%3C/svg%3E">
<link rel="stylesheet" href="style.css?v={asset_version()}">
</head>
<body>
<div class="app">
<nav class="side" aria-label="Sections">
  <a class="brand" href="#top"><span class="logo" aria-hidden="true"></span>Service Requests</a>
  <a href="#top"><span class="ni">&#9673;</span>Overview</a>
  <a href="#findings"><span class="ni">&#10022;</span>Key findings</a>
  <a href="#urbanna"><span class="ni">&#9670;</span>App review</a>
  <a href="#explore"><span class="ni">&#9776;</span>Explore</a>
  <a href="#types"><span class="ni">&#9636;</span>Request types</a>
  <a href="#districts"><span class="ni">&#9635;</span>Districts</a>
  <a href="#when"><span class="ni">&#9719;</span>When</a>
  <a href="#unusual"><span class="ni">&#9888;</span>Unusual</a>
  <a href="#how"><span class="ni">&#9881;</span>How it works</a>
  <a href="#quality"><span class="ni">&#10003;</span>Data quality</a>
  <p class="side-foot">Built by <a href="https://github.com/darrock712">Darrick Nguyen</a><br><a href="{REPO}">Source on GitHub</a></p>
</nav>
<main id="top">
<header class="topbar">
  <div>
    <p class="eyebrow">Data analytics project &middot; by <a href="https://github.com/darrock712">Darrick Nguyen</a></p>
    <h1>Seattle Service Requests</h1>
    <p class="lede">What residents report to the city through 311, Seattle&rsquo;s non-emergency service line, and what it means for app design.</p>
  </div>
  <p class="asof">Data through <b>{esc(s['last_request'][:10])}</b><br>refreshed every Monday</p>
</header>

<div class="hero">
  <section class="card snapshot">
    <div class="snap-top">
      {ring(app_share if app_share is not None else 0, 'via the app')}
      <div>
        <h2 class="plain">A year of Seattle service requests</h2>
        <p class="meta">{esc(s['first_request'][:10])} to {esc(s['last_request'][:10])} &middot; from the city's open
        <a href="https://data.seattle.gov/Community-and-Culture/Customer-Service-Requests/5ngg-rpne">Customer Service Requests</a> data</p>
        <a class="btn" href="#explore">Explore the data</a>
      </div>
    </div>
    <h3>At a glance</h3>
    <ul class="glance">
      <li><span class="ico c1" aria-hidden="true">#</span><b>{s['total_requests']:,}</b><small>requests</small></li>
      <li><span class="ico c2" aria-hidden="true">&#9684;</span><b>{s['pct_open']}%</b><small>still open</small></li>
      <li><span class="ico c3" aria-hidden="true">&#9733;</span><b>{esc(top[0]['request_type']) if top else 'n/a'}</b><small>most reported</small></li>
      <li><span class="ico c4" aria-hidden="true">&#9719;</span><b>{busiest_text}</b><small>busiest hour</small></li>
    </ul>
    <p class="pitch">An end-to-end pipeline that turns a year of raw City of Seattle service requests into tested SQL analysis and an interactive dashboard, rebuilt automatically every week, then uses the results to review the design of <a href="#urbanna">UrbanNa</a>, a reporting app I co-built.</p>
    <ul class="chips" aria-label="Tools used"><li>Python</li><li>SQL (SQLite)</li><li>REST API</li><li>pytest</li><li>GitHub Actions</li><li>JavaScript / SVG</li></ul>
  </section>
  <section class="card themes-card">
    <h2 class="mini">Request themes {sql_link('themes')}</h2>
    {bar_chart(results.get('themes', []), 'theme', 'requests', highlight='urbanna_focus')}
    <p class="note"><span class="swatch"></span>UrbanNa's focus</p>
    <a class="more" href="#urbanna">See the app review &rarr;</a>
  </section>
</div>

<section class="jump" aria-label="More to explore">
  <a class="jcard" href="#findings"><span class="ico c3" aria-hidden="true">&#10022;</span><span><b>Key findings</b><small>Five takeaways, each computed from the data.</small></span></a>
  <a class="jcard" href="#urbanna"><span class="ico c1" aria-hidden="true">&#9670;</span><span><b>App design review</b><small>Does the data back UrbanNa's design?</small></span></a>
  <a class="jcard" href="{REPO}/tree/main/sql/queries"><span class="ico c4" aria-hidden="true">&#8984;</span><span><b>Read the SQL</b><small>CTEs, window functions, views.</small></span></a>
  <a class="jcard" href="#how"><span class="ico c2" aria-hidden="true">&#9881;</span><span><b>How it works</b><small>API to SQLite to SQL to dashboard, tested in CI.</small></span></a>
</section>

<section id="findings" class="findings">
  <h2>Key findings</h2>
  <ul>{''.join(f'<li>{esc(f)}</li>' for f in findings(results))}</ul>
</section>

<section id="urbanna" class="urbanna">
  <h2>Does the data back my app's design? {sql_link('themes')}</h2>
  <p><a href="https://github.com/darrock712/UrbanNa">UrbanNa</a> is a city-issue reporting app I co-built on a team of six (Flutter, Firebase).
  It offers two report types, Construction and Hazard, and was designed around potholes, broken streetlights and fallen trees.
  Seattle's real requests are a way to test that design. A SQL classifier groups the city's ~40 request types into six themes;
  the orange bar in <a href="#top">Request themes</a> is UrbanNa's focus.</p>
  <div class="review">{''.join(f'<div class="pair"><p class="finding">{esc(f)}</p><p class="rec"><b>Recommendation:</b> {esc(r)}</p></div>' for f, r in urbanna_review(results))}</div>
</section>

<section id="explore" class="explore">
  <h2>Explore the data {sql_link('explore')}</h2>
  <p class="note">Filter by council district and request type; every chart below updates. Complete months only. The 12 most reported types are listed; the rest are grouped as "Other".</p>
  <div class="filters">
    <label>District <select id="f-district"></select></label>
    <label>Request type <select id="f-type"></select></label>
    <button type="button" id="f-reset">Reset</button>
  </div>
  <div class="tiles" id="x-tiles" aria-live="polite"></div>
  <div class="grid">
    <div><h3>Requests per month</h3><div id="x-month"></div></div>
    <div><h3 id="x-split-title">By request type</h3><div id="x-split"></div></div>
  </div>
  <noscript><p>Turn on JavaScript to use the filters. The full static report follows.</p></noscript>
  <script type="application/json" id="cube">{script_json(cube_payload(results.get('explore', [])))}</script>
</section>

<section id="types">
  <h2>Top 10 request types {sql_link('top_types')}</h2>
  {bar_chart(top, 'request_type', 'requests')}
  {table(top, [('request_type', 'Type'), ('requests', 'Requests'), ('pct_of_all', '% of all'), ('pct_open', '% still open')])}
</section>

<section id="districts">
  <h2>By council district {sql_link('districts')}</h2>
  {bar_chart(districts, 'district', 'requests')}
  {table(districts, [('district', 'District'), ('requests', 'Requests'), ('top_type', 'Most common type'), ('top_type_requests', 'Count')])}
</section>

<section id="when">
  <h2>When requests arrive {sql_link('weekday_hour')}</h2>
  <p>Busiest hour of the week: <b>{busiest_text}</b>.</p>
  {heatmap(results['weekday_hour'])}
</section>

<section id="unusual">
  <h2>Unusual last week {sql_link('anomalies')}</h2>
  {unusual(results.get('anomalies', []))}
</section>

<section id="channels">
  <h2>How people report {sql_link('channels')}</h2>
  {table(results['channels'], [('channel', 'Channel'), ('requests', 'Requests'), ('pct_of_all', '% of all')])}
</section>

<section id="how">
  <h2>How it works</h2>
  <ol class="steps">
    <li><b>Extract</b> &mdash; Python pages through the city's Socrata REST API and downloads {(q['rows_loaded'] or 0) + (q['rows_skipped'] or 0):,} raw rows (one year of requests).</li>
    <li><b>Clean and load</b> &mdash; each row is validated (ids, timestamps, ZIP codes, council districts), {q['rows_skipped'] or 0:,} bad or duplicate rows are dropped, and the rest load into an indexed SQLite table with a view that groups the city's ten statuses into open / closed / transferred.</li>
    <li><b>Check</b> &mdash; before anything is published, the build confirms the download is complete and recent, that few fields are missing, and that the city hasn't added a status the SQL doesn't know. If a check fails, the last good page stays up.</li>
    <li><b>Analyze in SQL</b> &mdash; {len(results)} query files (CTEs, window functions, conditional aggregation) produce every number on this page. Each chart links to its query.</li>
    <li><b>Test</b> &mdash; pytest checks the cleaning rules and every query against a small fixture with known answers (bad rows, duplicates, ties, empty data). The tests caught a ZIP-code validation bug before release.</li>
    <li><b>Export</b> &mdash; a flat, pivot-ready table (month &times; theme &times; request type &times; district &times; channel &times; status) is written as <a href="{EXPORT_CSV}" download>CSV for Excel or Power BI</a> {sql_link_export()}, so the same numbers can be explored in a PivotTable or a Power BI report.</li>
    <li><b>Publish</b> &mdash; GitHub Actions runs the tests, re-downloads the data and redeploys this page to GitHub Pages every Monday, so the dashboard never goes stale.</li>
  </ol>
</section>

<section id="quality">
  <h2>Data quality {sql_link('data_quality')}</h2>
  <p>{q['rows_skipped'] or 0:,} raw rows were skipped while loading (no id, no type, a bad timestamp, or a duplicate id). Of the {q['rows_loaded']:,} rows kept:</p>
  {table(quality, [('field', 'Field'), ('pct', '% missing')])}
</section>

<footer>
  <p>Generated {generated:%Y-%m-%d %H:%M} UTC. Data: City of Seattle, public domain. "Still open" counts the statuses Reported, Open, New and Duplicate (Open).
  Some departments track the actual work in their own systems, so a request can stay "Reported" here after it is fixed (potholes are the clearest case); read "% still open" as "not closed in this dataset".
  Every number on this page comes from a SQL file in <code>sql/queries/</code>.</p>
</footer>
</main>
</div>
<script src="explore.js?v={asset_version()}" defer></script>
</body>
</html>
"""


def write_export(db_path: Path, out: Path) -> int:
    """Write the pivot-ready monthly table (sql/exports/powerbi_monthly.sql) as CSV. Returns data rows."""
    con = sqlite3.connect(db_path)
    try:
        cur = con.execute((EXPORTS / "powerbi_monthly.sql").read_text(encoding="utf-8"))
        rows = cur.fetchall()
        header = [d[0] for d in cur.description]
    finally:
        con.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel opens it as UTF-8
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    return len(rows)


def write_site(db_path: Path, site_dir: Path) -> Path:
    results = run_queries(db_path)
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "index.html").write_text(render(results), encoding="utf-8")
    (site_dir / "data.json").write_text(json.dumps(results, separators=(",", ":")), encoding="utf-8")
    for name in ("style.css", "explore.js"):
        (site_dir / name).write_text((ROOT / "pipeline" / name).read_text(encoding="utf-8"), encoding="utf-8")
    (site_dir / "og.png").write_bytes((ROOT / "pipeline" / "og.png").read_bytes())
    write_export(db_path, site_dir / EXPORT_CSV)
    return site_dir / "index.html"
