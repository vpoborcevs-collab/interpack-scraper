#!/usr/bin/env python3
"""
Interpack 2026 Exhibitor Scraper
Collects all exhibitor profiles → exhibitors.csv + exhibitors.json

Usage:
  pip install requests
  python scraper.py

Resumes automatically if interrupted (uses cache/exhibitors_raw.json).
"""

import csv
import json
import re
import time
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

# ── Config ────────────────────────────────────────────────────────────────────

BASE_URL  = "https://www.interpack.com/vis-api/vis/v2/en"
HEADERS   = {
    "Accept":  "application/json, text/plain, */*",
    "Origin":  "https://www.interpack.com",
    "Referer": "https://www.interpack.com/vis/v1/en/search?ticket=g_u_e_s_t&f_type=profile",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
}
PARAMS_BASE = {"ticket": "g_u_e_s_t", "domain": "www.interpack.com"}
PAGE_SIZE   = 100
WORKERS     = 8       # parallel detail requests
DELAY_S     = 0.1     # polite delay between batches

OUT_DIR     = Path(__file__).parent
CACHE_FILE  = OUT_DIR / "cache" / "exhibitors_raw.json"
CSV_FILE    = OUT_DIR / "exhibitors.csv"
JSON_FILE   = OUT_DIR / "exhibitors.json"

# ── Fetch helpers ─────────────────────────────────────────────────────────────

def _make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    return s

# One session per thread via thread-local storage
import threading
_local = threading.local()

def _session() -> requests.Session:
    if not hasattr(_local, "session"):
        _local.session = _make_session()
    return _local.session


def fetch_search_page(start: int) -> list[dict]:
    for attempt in range(5):
        r = _make_session().get(
            f"{BASE_URL}/search",
            params={**PARAMS_BASE, "f_type": "profile", "_rows": PAGE_SIZE, "_start": start},
            timeout=20,
        )
        if r.status_code == 429:
            wait = 10 * (attempt + 1)
            print(f"\n  Rate limited on search, waiting {wait}s...")
            time.sleep(wait)
            continue
        r.raise_for_status()
        data = r.json()
        return data.get("docs", []), data.get("meta", {}).get("total", 0)
    raise RuntimeError("Search endpoint rate-limited after 5 retries")


def fetch_detail(exh_id: str) -> dict | None:
    for attempt in range(3):
        try:
            r = _session().get(
                f"{BASE_URL}/exhibitors/{exh_id}",
                params=PARAMS_BASE,
                timeout=20,
            )
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                time.sleep(2 ** attempt)
                continue
            if r.status_code == 404:
                return None
        except Exception as e:
            if attempt == 2:
                print(f"  ⚠ {exh_id}: {e}")
            time.sleep(1)
    return None


# ── Data extraction ───────────────────────────────────────────────────────────

def strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&lt;", "<", text)
    text = re.sub(r"&gt;", ">", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract(raw: dict) -> dict:
    prof  = raw.get("profile", {})
    cats  = raw.get("categories", [])

    # Website — first HTTP link from links[]
    website = ""
    for lnk in prof.get("links", []):
        href = lnk.get("link", "")
        if href.startswith("http"):
            website = href
            break

    # Email
    email = prof.get("email", "") or prof.get("getInTouchEmail", "")

    # Address
    addr  = prof.get("profileAddress", {})
    city    = addr.get("city", "")
    country = addr.get("country", "")
    zip_    = addr.get("zip", "")

    # Phone
    phone = (prof.get("phone") or {}).get("phone", "")

    # Hall / Stand
    locs  = prof.get("locations", [])
    halls = "; ".join(
        f"{l.get('area', '')} / {l.get('stand', '')}" for l in locs
    )

    # Product categories — hierarchical, all levels
    # catalogIndex like "01.02.02.02" → depth by dot-count
    cat_labels   = []   # all unique category labels (depth 1+)
    cat_codes    = []   # matching codes
    top_cats     = []   # only depth-1 (xx.xx) top-level groups
    product_list = []   # specific products listed under categories

    for cat in cats:
        label = cat.get("label", "").strip()
        code  = cat.get("catalogIndex", "")
        depth = code.count(".") + 1 if code else 0

        if label:
            cat_labels.append(label)
            cat_codes.append(code)
        if depth == 2:          # e.g. "01.02" = main group
            top_cats.append(label)

        for prod in cat.get("productList", []):
            pl = prod.get("label", "").strip()
            if pl:
                product_list.append(pl)

    return {
        "exh_id":          raw.get("exhibitorId", ""),
        "name":            prof.get("name", ""),
        "country":         country,
        "city":            city,
        "zip":             zip_,
        "phone":           phone,
        "email":           email,
        "website":         website,
        "hall_stand":      halls,
        "premium":         prof.get("premium", False),
        # categories: semicolon-separated for easy filtering in Excel
        "categories_top":  "; ".join(dict.fromkeys(top_cats)),
        "categories_all":  "; ".join(dict.fromkeys(cat_labels)),
        "category_codes":  "; ".join(cat_codes),
        "products":        "; ".join(dict.fromkeys(product_list)),
        "description":     strip_html(prof.get("text", ""))[:500],
    }


# ── Main ──────────────────────────────────────────────────────────────────────

def load_cache() -> dict:
    CACHE_FILE.parent.mkdir(exist_ok=True)
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text())
    return {}


def save_cache(cache: dict) -> None:
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=2))


def main():
    print("Interpack 2026 Scraper\n")

    # Step 1 — collect all exh IDs via paginated search
    print("Step 1: Collecting exhibitor list...")
    _, total = fetch_search_page(0)
    print(f"  Total exhibitors: {total}")

    all_docs: list[dict] = []
    start = 0
    while start < total:
        docs, _ = fetch_search_page(start)
        all_docs.extend(docs)
        print(f"  {len(all_docs)}/{total}", end="\r", flush=True)
        start += PAGE_SIZE
        time.sleep(DELAY_S)

    print(f"\n  Collected {len(all_docs)} IDs.\n")

    # Step 2 — fetch detail for each exhibitor (with resume from cache)
    print("Step 2: Fetching exhibitor details...")
    cache = load_cache()
    ids_todo = [d["exh"] for d in all_docs if d["exh"] not in cache]
    print(f"  Cached: {len(cache)}, remaining: {len(ids_todo)}")

    done = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(fetch_detail, exh_id): exh_id for exh_id in ids_todo}
        for fut in as_completed(futures):
            exh_id = futures[fut]
            result = fut.result()
            if result:
                cache[exh_id] = result
            done += 1
            if done % 50 == 0:
                save_cache(cache)
                print(f"  {done + len(cache) - len(ids_todo) + len(ids_todo) - done + done}/{total}  ({done} new)", end="\r", flush=True)
            time.sleep(0.02)

    save_cache(cache)
    print(f"\n  Done. {len(cache)} entries cached.\n")

    # Step 3 — extract structured data
    print("Step 3: Extracting fields...")
    rows = []
    for exh_id, raw in cache.items():
        try:
            rows.append(extract(raw))
        except Exception as e:
            print(f"  ⚠ extract error {exh_id}: {e}")

    # Sort by country, then name
    rows.sort(key=lambda r: (r["country"], r["name"]))

    # Step 4 — write CSV
    if rows:
        fields = list(rows[0].keys())
        with open(CSV_FILE, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print(f"  CSV → {CSV_FILE}  ({len(rows)} rows)")

    # Step 5 — write JSON
    JSON_FILE.write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    print(f"  JSON → {JSON_FILE}")

    # Quick stats
    countries = {}
    for r in rows:
        c = r["country"] or "Unknown"
        countries[c] = countries.get(c, 0) + 1
    top5 = sorted(countries.items(), key=lambda x: -x[1])[:5]
    print(f"\nTop countries: {', '.join(f'{c} ({n})' for c, n in top5)}")
    emails = sum(1 for r in rows if r["email"])
    sites  = sum(1 for r in rows if r["website"])
    print(f"With email: {emails}/{len(rows)}  |  With website: {sites}/{len(rows)}")
    print("\nDone!")


if __name__ == "__main__":
    main()
