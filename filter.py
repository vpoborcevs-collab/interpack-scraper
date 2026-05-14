#!/usr/bin/env python3
"""
filter.py — Filter interpack exhibitors by keywords, country, or category.

Examples:
  python3 filter.py --keywords "labeling printing"
  python3 filter.py --keywords "conveyor" --country Germany
  python3 filter.py --country Italy
  python3 filter.py --category "Bottles"
  python3 filter.py --keywords "packaging machinery" --has-email --output prospects.csv
  python3 filter.py --list-categories
  python3 filter.py --list-countries
"""

import argparse
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent

SEARCH_FIELDS = ["name", "categories_all", "categories_top", "products", "description"]


def load_data() -> list[dict]:
    f = HERE / "exhibitors.json"
    if not f.exists():
        sys.exit("exhibitors.json not found. Run scraper.py first.")
    return json.loads(f.read_text())


def match_keywords(row: dict, keywords: list[str]) -> bool:
    hay = " ".join((row.get(f) or "") for f in SEARCH_FIELDS).lower()
    return all(kw.lower() in hay for kw in keywords)


def write_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        print("No results.")
        return
    fields = ["name", "country", "city", "email", "website", "phone",
              "hall_stand", "categories_top", "categories_all", "products", "description"]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"Saved {len(rows)} rows → {path}")


def main():
    parser = argparse.ArgumentParser(description="Filter Interpack 2026 exhibitors")
    parser.add_argument("--keywords",  "-k", nargs="+", help="Keywords to search (AND logic, space-separated)")
    parser.add_argument("--country",   "-c", help="Country name (exact or partial, case-insensitive)")
    parser.add_argument("--category",  "-g", help="Category filter (partial match, case-insensitive)")
    parser.add_argument("--has-email", "-e", action="store_true", help="Only rows with email")
    parser.add_argument("--premium",   "-p", action="store_true", help="Only premium exhibitors")
    parser.add_argument("--output",    "-o", help="Output CSV filename (default: auto-named)")
    parser.add_argument("--list-categories", action="store_true", help="Print all unique top categories")
    parser.add_argument("--list-countries",  action="store_true", help="Print all countries with counts")
    args = parser.parse_args()

    data = load_data()

    # Info commands
    if args.list_categories:
        from collections import Counter
        cats = Counter()
        for r in data:
            for c in r.get("categories_top", "").split("; "):
                c = c.strip()
                if c:
                    cats[c] += 1
        print(f"\n{'Category':<60} Count")
        print("-" * 70)
        for cat, n in sorted(cats.items(), key=lambda x: -x[1]):
            print(f"  {cat:<58} {n}")
        return

    if args.list_countries:
        from collections import Counter
        countries = Counter(r["country"] for r in data if r["country"])
        print(f"\n{'Country':<30} Count")
        print("-" * 40)
        for country, n in sorted(countries.items(), key=lambda x: -x[1]):
            print(f"  {country:<28} {n}")
        return

    # Filtering
    results = data

    if args.keywords:
        keywords = " ".join(args.keywords).split()
        results = [r for r in results if match_keywords(r, keywords)]
        print(f"  keywords {keywords}: {len(results)} matches")

    if args.country:
        q = args.country.lower()
        results = [r for r in results if q in r.get("country", "").lower()]
        print(f"  country '{args.country}': {len(results)} matches")

    if args.category:
        q = args.category.lower()
        results = [r for r in results
                   if q in r.get("categories_all", "").lower()
                   or q in r.get("categories_top", "").lower()]
        print(f"  category '{args.category}': {len(results)} matches")

    if args.has_email:
        results = [r for r in results if r.get("email")]
        print(f"  with email: {len(results)} matches")

    if args.premium:
        results = [r for r in results if r.get("premium")]
        print(f"  premium only: {len(results)} matches")

    if not results:
        print("No results found.")
        return

    # Summary
    print(f"\n{'─'*50}")
    print(f"  Results: {len(results)}")
    from collections import Counter
    top_countries = Counter(r["country"] for r in results).most_common(5)
    print(f"  Top countries: {', '.join(f'{c} ({n})' for c,n in top_countries)}")
    print(f"  With email:    {sum(1 for r in results if r.get('email'))}")
    print(f"  With website:  {sum(1 for r in results if r.get('website'))}")
    print()

    # Print first 10 as preview
    print(f"{'Company':<40} {'Country':<15} {'Email':<30}")
    print("─" * 90)
    for r in results[:10]:
        print(f"  {r['name'][:38]:<38} {r['country'][:13]:<13} {r.get('email','')[:28]}")
    if len(results) > 10:
        print(f"  … and {len(results)-10} more")
    print()

    # Output
    if args.output:
        out_path = Path(args.output)
    else:
        tag = "_".join(args.keywords or [])
        if args.country:
            tag += f"_{args.country.replace(' ','_')}"
        if args.category:
            tag += f"_{args.category[:20].replace(' ','_')}"
        tag = tag.strip("_") or "all"
        out_path = HERE / f"filtered_{tag}.csv"

    write_csv(results, out_path)


if __name__ == "__main__":
    main()
