// Sidebar: highlight the link for the section currently on screen.
(() => {
  const links = [...document.querySelectorAll(".side a[href^='#']")].filter((a) => !a.classList.contains("brand"));
  const byId = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
  const targets = [...byId.keys()].map((id) => document.getElementById(id)).filter(Boolean);
  if (!("IntersectionObserver" in window) || !targets.length) return;
  const seen = new Map();
  const io = new IntersectionObserver((entries) => {
    for (const e of entries) seen.set(e.target.id, e.isIntersecting);
    // #top is <main> itself and always intersects, so it only wins when no section does.
    const current = targets.find((t) => t.id !== "top" && seen.get(t.id)) || targets.find((t) => t.id === "top");
    if (!current) return;
    links.forEach((a) => a.classList.toggle("active", a === byId.get(current.id)));
  }, { rootMargin: "-10% 0px -70% 0px" });
  targets.forEach((t) => io.observe(t));
})();
// Interactive "Explore the data" panel. Reads the cube embedded by report.py and redraws
// the tiles and charts whenever a filter changes. No libraries; charts are plain SVG.
(() => {
  "use strict";
  const el = document.getElementById("cube");
  if (!el) return;
  const cube = JSON.parse(el.textContent);
  const SVG = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const fmt = (n) => n.toLocaleString("en-US");
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const districtName = (d) => (d === 0 ? "Unknown" : `District ${d}`);

  const fDistrict = $("f-district");
  const fType = $("f-type");

  function option(select, value, text) {
    const o = document.createElement("option");
    o.value = value;
    o.textContent = text;
    select.append(o);
  }
  option(fDistrict, "", "All districts");
  [...new Set(cube.rows.map((r) => r[1]))].sort((a, b) => (a || 99) - (b || 99))
    .forEach((d) => option(fDistrict, String(d), districtName(d)));
  option(fType, "", "All types");
  cube.types.forEach((t, i) => option(fType, String(i), t));

  function node(tag, attrs, text) {
    const n = document.createElementNS(SVG, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text !== undefined) n.textContent = text;
    return n;
  }

  function columnChart(target, labels, values) {
    const w = 420, h = 230, plot = h - 40, step = w / Math.max(labels.length, 1);
    const top = Math.max(...values, 1);
    const svg = node("svg", { viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": "Requests per month" });
    values.forEach((v, i) => {
      const bh = Math.max(2, (plot * v) / top), x = i * step + step * 0.15;
      const rect = node("rect", { x: x.toFixed(1), y: (plot - bh + 10).toFixed(1), width: (step * 0.7).toFixed(1), height: bh.toFixed(1), rx: 6, class: "col" });
      rect.append(node("title", {}, `${labels[i]}: ${fmt(v)}`));
      svg.append(rect);
      const [yy, mm] = labels[i].split("-");
      svg.append(node("text", { x: (x + step * 0.35).toFixed(1), y: h - 8, "text-anchor": "middle", class: "small" }, mm === "01" ? `'${yy.slice(2)}` : MONTHS[+mm - 1]));
    });
    target.replaceChildren(svg);
  }

  // Same rounded bars as the static report, but each row is a button that filters.
  function barChart(target, items, onPick) {
    const top = Math.max(...items.map((it) => it.value), 1);
    const list = document.createElement("ul");
    list.className = "bars pickable";
    for (const it of items) {
      const li = document.createElement("li");
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = it.selected ? "bar sel" : "bar";
      btn.title = `${it.label}: ${fmt(it.value)} (click to filter)`;
      const label = document.createElement("span");
      label.className = "bl";
      label.textContent = it.label;
      const track = document.createElement("span");
      track.className = "track";
      const fill = document.createElement("span");
      fill.className = "fill";
      fill.style.width = `${Math.max(1.5, (100 * it.value) / top).toFixed(1)}%`;
      track.append(fill);
      const val = document.createElement("span");
      val.className = "bv";
      val.textContent = fmt(it.value);
      btn.append(label, track, val);
      btn.addEventListener("click", () => onPick(it.key));
      li.append(btn);
      list.append(li);
    }
    target.replaceChildren(list);
  }

  function tile(big, small) {
    const div = document.createElement("div");
    div.className = "tile";
    const b = document.createElement("span");
    b.className = "big";
    b.textContent = big;
    const s = document.createElement("span");
    s.textContent = small;
    div.append(b, s);
    return div;
  }

  function draw() {
    const d = fDistrict.value === "" ? null : +fDistrict.value;
    const t = fType.value === "" ? null : +fType.value;
    const rows = cube.rows.filter((r) => (d === null || r[1] === d) && (t === null || r[0] === t));

    let total = 0, open = 0;
    const perMonth = new Array(cube.months.length).fill(0);
    for (const [, , mi, n, o] of rows) {
      total += n;
      open += o;
      perMonth[mi] += n;
    }

    // Cross-filter: the breakdown ignores its own dimension, so picking a district still
    // shows every district (with the pick highlighted) instead of a single bar.
    const byType = t === null;
    const split = new Map();
    for (const [ti, di, , n] of cube.rows) {
      if (byType ? d !== null && di !== d : ti !== t) continue;
      const key = byType ? ti : di;
      split.set(key, (split.get(key) || 0) + n);
    }
    const items = [...split.entries()]
      .map(([key, value]) => ({ key, value, label: byType ? cube.types[key] : districtName(key), selected: !byType && key === d }))
      .sort((a, b) => b.value - a.value);

    const lead = items[0];
    $("x-tiles").replaceChildren(
      tile(fmt(total), "requests"),
      tile(total ? `${((100 * open) / total).toFixed(1)}%` : "n/a", "not closed in this dataset"),
      tile(fmt(Math.round(total / Math.max(cube.months.length, 1))), "per month on average"),
      tile(lead ? lead.label : "n/a", byType ? "most reported type" : "district with the most of this type"),
    );
    columnChart($("x-month"), cube.months, perMonth);
    $("x-split-title").textContent = byType ? "By request type (click a bar to filter)" : "By district, all districts (click to filter)";
    barChart($("x-split"), items, (key) => {
      if (t === null) fType.value = String(key); else fDistrict.value = String(key);
      update();
    });
  }

  // Keep the filters in the URL so a filtered view can be shared, e.g. #district=3&type=2.
  function update() {
    const p = new URLSearchParams();
    if (fDistrict.value) p.set("district", fDistrict.value);
    if (fType.value) p.set("type", fType.value);
    history.replaceState(null, "", p.toString() ? `#${p}` : location.pathname + location.search);
    draw();
  }
  const start = new URLSearchParams(location.hash.slice(1));
  const pick = (select, v) => { if (v !== null && [...select.options].some((o) => o.value === v)) select.value = v; };
  pick(fDistrict, start.get("district"));
  pick(fType, start.get("type"));

  fDistrict.addEventListener("change", update);
  fType.addEventListener("change", update);
  $("f-reset").addEventListener("click", () => { fDistrict.value = ""; fType.value = ""; update(); });
  draw();
})();
