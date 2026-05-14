#!/usr/bin/env python3
"""
build_viewer.py — generates viewer.html with exhibitor data embedded.
Run: python3 build_viewer.py
Then: open viewer.html
"""

import json
from pathlib import Path

HERE = Path(__file__).parent
data = json.loads((HERE / "exhibitors.json").read_text())

# Collect unique countries and top-level categories for filter dropdowns
countries = sorted({r["country"] for r in data if r["country"]})
all_cats = set()
for r in data:
    for c in r.get("categories_top", "").split("; "):
        c = c.strip()
        if c and c != "Others":
            all_cats.add(c)
categories = sorted(all_cats)

data_js = json.dumps(data, ensure_ascii=False)

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Interpack 2026 — Exhibitors ({len(data)})</title>
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
  :root {{
    --bg: #0f1117; --bg2: #1a1d27; --bg3: #222638;
    --border: #2e3347; --accent: #4f7df3; --accent2: #38bdf8;
    --text: #e2e8f0; --dim: #94a3b8; --dim2: #64748b;
    --green: #22c55e; --orange: #f97316;
  }}
  body {{ background: var(--bg); color: var(--text); font-family: Inter, -apple-system, sans-serif; font-size: 13px; }}
  a {{ color: var(--accent2); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}

  /* HEADER */
  .header {{ background: var(--bg2); border-bottom: 1px solid var(--border); padding: 14px 24px; display: flex; align-items: center; gap: 20px; flex-wrap: wrap; }}
  .header h1 {{ font-size: 16px; font-weight: 700; color: var(--text); white-space: nowrap; }}
  .header h1 span {{ color: var(--accent); }}

  /* FILTERS */
  .filters {{ display: flex; gap: 10px; flex-wrap: wrap; flex: 1; }}
  .filters input, .filters select {{
    background: var(--bg3); border: 1px solid var(--border); color: var(--text);
    border-radius: 6px; padding: 6px 10px; font-size: 12px; outline: none;
    transition: border-color .15s;
  }}
  .filters input {{ min-width: 220px; flex: 1; }}
  .filters select {{ min-width: 160px; }}
  .filters input:focus, .filters select:focus {{ border-color: var(--accent); }}
  .filters input::placeholder {{ color: var(--dim2); }}

  /* STATS BAR */
  .statsbar {{
    background: var(--bg2); border-bottom: 1px solid var(--border);
    padding: 8px 24px; display: flex; gap: 20px; align-items: center;
  }}
  .stat {{ font-size: 12px; color: var(--dim); }}
  .stat b {{ color: var(--text); }}
  .export-btn {{
    margin-left: auto; background: var(--accent); color: #fff; border: none;
    border-radius: 6px; padding: 5px 14px; font-size: 12px; cursor: pointer;
    font-weight: 600; transition: opacity .15s;
  }}
  .export-btn:hover {{ opacity: .85; }}

  /* TABLE */
  .table-wrap {{ overflow-x: auto; padding: 0 24px 24px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
  th {{
    text-align: left; padding: 8px 10px; font-size: 11px; font-weight: 600;
    color: var(--dim); text-transform: uppercase; letter-spacing: .04em;
    border-bottom: 1px solid var(--border); cursor: pointer; white-space: nowrap;
    user-select: none;
  }}
  th:hover {{ color: var(--text); }}
  th .sort-arrow {{ opacity: .4; margin-left: 4px; }}
  th.sorted .sort-arrow {{ opacity: 1; color: var(--accent); }}
  td {{ padding: 7px 10px; border-bottom: 1px solid #1e2233; vertical-align: top; }}
  tr:hover td {{ background: var(--bg2); }}
  .num {{ color: var(--dim2); font-size: 11px; }}
  .company-name {{ font-weight: 600; color: var(--text); }}
  .badge {{
    display: inline-block; padding: 1px 7px; border-radius: 99px; font-size: 10px;
    font-weight: 600; background: rgba(79,125,243,.15); color: var(--accent);
    border: 1px solid rgba(79,125,243,.3); margin: 1px 2px 1px 0; white-space: nowrap;
  }}
  .badge.cat {{ background: rgba(56,189,248,.1); color: var(--accent2); border-color: rgba(56,189,248,.25); }}
  .badge.prod {{ background: rgba(34,197,94,.08); color: #4ade80; border-color: rgba(34,197,94,.2); font-weight: 400; }}
  .email-link {{ color: var(--green); font-size: 11px; }}
  .hall {{ color: var(--orange); font-size: 11px; font-weight: 600; }}
  .country-cell {{ white-space: nowrap; }}
  .flag {{ margin-right: 4px; }}

  /* PAGINATION */
  .pagination {{
    display: flex; justify-content: center; align-items: center;
    gap: 6px; padding: 20px 24px;
  }}
  .page-btn {{
    background: var(--bg3); border: 1px solid var(--border); color: var(--dim);
    border-radius: 6px; padding: 4px 10px; font-size: 12px; cursor: pointer;
    transition: all .15s;
  }}
  .page-btn:hover, .page-btn.active {{
    background: var(--accent); border-color: var(--accent); color: #fff;
  }}
  .page-btn:disabled {{ opacity: .3; cursor: default; }}
  .page-info {{ font-size: 12px; color: var(--dim); padding: 0 10px; }}

  /* EMPTY */
  .empty {{ text-align: center; padding: 60px; color: var(--dim2); }}
</style>
</head>
<body>

<div class="header">
  <h1>Interpack <span>2026</span> &mdash; Exhibitors</h1>
  <div class="filters">
    <input type="search" id="search" placeholder="Search company, category, product, email…">
    <select id="filterCountry">
      <option value="">All countries</option>
      {''.join(f'<option value="{c}">{c}</option>' for c in countries)}
    </select>
    <select id="filterCat">
      <option value="">All categories</option>
      {''.join(f'<option value="{c}">{c}</option>' for c in categories)}
    </select>
  </div>
</div>

<div class="statsbar">
  <div class="stat">Shown: <b id="statShown">—</b></div>
  <div class="stat">Total: <b>{len(data)}</b></div>
  <div class="stat">With email: <b>{sum(1 for r in data if r.get('email'))}</b></div>
  <div class="stat">Countries: <b>{len(countries)}</b></div>
  <button class="export-btn" onclick="exportCSV()">⬇ Export CSV</button>
</div>

<div class="table-wrap">
  <table id="table">
    <thead>
      <tr>
        <th data-col="name" class="sorted">Company <span class="sort-arrow">↑</span></th>
        <th data-col="description">Description <span class="sort-arrow">↕</span></th>
        <th data-col="country">Country <span class="sort-arrow">↕</span></th>
        <th data-col="city">City <span class="sort-arrow">↕</span></th>
        <th data-col="hall_stand">Hall / Stand <span class="sort-arrow">↕</span></th>
        <th data-col="email">Email <span class="sort-arrow">↕</span></th>
        <th data-col="website">Website <span class="sort-arrow">↕</span></th>
        <th>Categories</th>
        <th>Products</th>
      </tr>
    </thead>
    <tbody id="tbody"></tbody>
  </table>
  <div class="empty" id="empty" style="display:none">No results found</div>
</div>
<div class="pagination" id="pagination"></div>

<script>
const ALL = {data_js};
const PAGE_SIZE = 50;

let filtered = [...ALL];
let sortCol = "name";
let sortDir = 1;
let page = 0;

const search    = document.getElementById("search");
const filterCat = document.getElementById("filterCat");
const filterCtry= document.getElementById("filterCountry");

search.addEventListener("input",    applyFilters);
filterCat.addEventListener("change", applyFilters);
filterCtry.addEventListener("change",applyFilters);

document.querySelectorAll("th[data-col]").forEach(th => {{
  th.addEventListener("click", () => {{
    const col = th.dataset.col;
    if (sortCol === col) sortDir *= -1;
    else {{ sortCol = col; sortDir = 1; }}
    document.querySelectorAll("th").forEach(t => {{
      t.classList.remove("sorted");
      const a = t.querySelector(".sort-arrow");
      if (a) a.textContent = "↕";
    }});
    th.classList.add("sorted");
    const arrow = th.querySelector(".sort-arrow");
    if (arrow) arrow.textContent = sortDir === 1 ? "↑" : "↓";
    renderPage();
  }});
}});

function applyFilters() {{
  const q    = search.value.toLowerCase().trim();
  const cat  = filterCat.value.toLowerCase();
  const ctry = filterCtry.value;
  filtered = ALL.filter(r => {{
    if (ctry && r.country !== ctry) return false;
    if (cat && !r.categories_all.toLowerCase().includes(cat) &&
               !r.categories_top.toLowerCase().includes(cat)) return false;
    if (q) {{
      const hay = [r.name, r.country, r.city, r.email,
                   r.categories_all, r.products, r.website].join(" ").toLowerCase();
      if (!q.split(" ").every(w => hay.includes(w))) return false;
    }}
    return true;
  }});
  page = 0;
  renderPage();
}}

function renderPage() {{
  const sorted = [...filtered].sort((a, b) => {{
    const av = (a[sortCol] || "").toString().toLowerCase();
    const bv = (b[sortCol] || "").toString().toLowerCase();
    return av < bv ? -sortDir : av > bv ? sortDir : 0;
  }});

  document.getElementById("statShown").textContent = filtered.length;

  const start = page * PAGE_SIZE;
  const slice = sorted.slice(start, start + PAGE_SIZE);

  const tbody = document.getElementById("tbody");
  if (slice.length === 0) {{
    tbody.innerHTML = "";
    document.getElementById("empty").style.display = "block";
  }} else {{
    document.getElementById("empty").style.display = "none";
    tbody.innerHTML = slice.map((r, i) => `
      <tr>
        <td style="max-width:90px"><div class="company-name" style="font-size:11px">${{r.name}}</div></td>
        <td style="max-width:2000px;min-width:700px;color:#94a3b8;font-size:11px">${{r.description ? r.description.slice(0,800) + (r.description.length>800?'…':'') : '<span style="color:#475569">—</span>'}}</td>
        <td>${{r.country || '—'}}</td>
        <td style="color:#94a3b8">${{r.city || '—'}}</td>
        <td><span class="hall">${{r.hall_stand || "—"}}</span></td>
        <td>${{r.email ? `<a class="email-link" href="mailto:${{r.email}}">${{r.email}}</a>` : '<span style="color:#475569">—</span>'}}</td>
        <td>${{r.website ? `<a href="${{r.website}}" target="_blank" rel="noopener">${{r.website.replace(/^https?:\\/\\//,'')}}</a>` : '<span style="color:#475569">—</span>'}}</td>
        <td style="max-width:120px;min-width:80px">${{r.categories_top.split("; ").filter(Boolean).map(c => `<span class="badge cat">${{c}}</span>`).join("")}}</td>
        <td style="max-width:120px;min-width:80px">${{r.products.split("; ").filter(Boolean).slice(0,4).map(p => `<span class="badge prod">${{p}}</span>`).join("")}}</td>
      </tr>`).join("");
  }}

  renderPagination(sorted.length);
}}

function renderPagination(total) {{
  const pages = Math.ceil(total / PAGE_SIZE);
  const el = document.getElementById("pagination");
  if (pages <= 1) {{ el.innerHTML = ""; return; }}

  let html = `<button class="page-btn" onclick="goPage(${{page-1}})" ${{page===0?"disabled":""}}>← Prev</button>`;
  const range = [];
  for (let i = 0; i < pages; i++) {{
    if (i === 0 || i === pages-1 || Math.abs(i - page) <= 2) range.push(i);
    else if (range[range.length-1] !== "…") range.push("…");
  }}
  range.forEach(i => {{
    if (i === "…") html += `<span class="page-info">…</span>`;
    else html += `<button class="page-btn ${{i===page?"active":""}}" onclick="goPage(${{i}})">${{i+1}}</button>`;
  }});
  html += `<button class="page-btn" onclick="goPage(${{page+1}})" ${{page===pages-1?"disabled":""}}>Next →</button>`;
  html += `<span class="page-info">${{page*PAGE_SIZE+1}}–${{Math.min((page+1)*PAGE_SIZE,total)}} of ${{total}}</span>`;
  el.innerHTML = html;
}}

function goPage(p) {{
  page = p;
  renderPage();
  window.scrollTo(0, 0);
}}

function exportCSV() {{
  const cols = ["name","country","city","email","website","phone","hall_stand","categories_top","categories_all","products","description"];
  const header = cols.join(",");
  const rows = filtered.map(r =>
    cols.map(c => `"${{(r[c]||"").toString().replace(/"/g,'""')}}"`).join(",")
  );
  const blob = new Blob([header + "\\n" + rows.join("\\n")], {{type:"text/csv;charset=utf-8;"}});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `interpack2026_filtered_${{filtered.length}}.csv`;
  a.click();
}}

applyFilters();
</script>
</body>
</html>"""

out = HERE / "viewer.html"
out.write_text(html, encoding="utf-8")
print(f"viewer.html written — {len(data)} exhibitors embedded")
print(f"Open with: open {out}")
