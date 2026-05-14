#!/usr/bin/env python3
"""
enrich_emails.py
Fetches websites of exhibitors missing email and extracts addresses.

Run: python3 enrich_emails.py
"""

import json
import re
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

HERE = Path(__file__).parent
JSON_FILE = HERE / "exhibitors.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,*/*",
}

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

# Domains to skip (generic/noisy)
SKIP_DOMAINS = {"example.com", "sentry.io", "w3.org", "schema.org",
                "googleapis.com", "cloudflare.com", "jquery.com"}

CONTACT_SLUGS = ["/contact", "/contact-us", "/contacts", "/iletisim",
                 "/kontakt", "/contacto", "/contatto", "/en/contact"]


def clean_emails(emails: list[str]) -> list[str]:
    result = []
    for e in emails:
        e = e.lower().strip(".")
        domain = e.split("@")[-1]
        if any(s in domain for s in SKIP_DOMAINS):
            continue
        # Skip image/font/script false positives
        if re.search(r"\.(png|jpg|gif|svg|js|css|woff|ttf)$", domain):
            continue
        if e not in result:
            result.append(e)
    return result


def fetch_emails_from_url(url: str) -> list[str]:
    try:
        r = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=True)
        if r.status_code == 200:
            # prefer mailto: links first (most reliable)
            mailto = re.findall(r'mailto:([^"\'>\s?&]+)', r.text)
            found = clean_emails(mailto)
            if found:
                return found
            # fallback: scan all text
            all_found = EMAIL_RE.findall(r.text)
            return clean_emails(all_found)
    except Exception:
        pass
    return []


def find_email(row: dict) -> str | None:
    base = row["website"].rstrip("/")

    # Try homepage first
    emails = fetch_emails_from_url(base)
    if emails:
        return emails[0]

    # Try contact page variations
    for slug in CONTACT_SLUGS:
        emails = fetch_emails_from_url(base + slug)
        if emails:
            return emails[0]
        time.sleep(0.1)

    return None


def main():
    data = json.loads(JSON_FILE.read_text())

    targets = [r for r in data if not r.get("email") and r.get("website")]
    print(f"Companies without email (have website): {len(targets)}\n")

    found_count = 0

    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = {pool.submit(find_email, row): row for row in targets}
        for fut in as_completed(futures):
            row = futures[fut]
            email = fut.result()
            if email:
                row["email"] = email
                found_count += 1
                print(f"  ✓ {row['name'][:45]:<45} {email}")
            else:
                print(f"  – {row['name'][:45]}")

    print(f"\nFound {found_count}/{len(targets)} emails")

    # Save updated JSON
    JSON_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"Updated {JSON_FILE}")

    # Rebuild CSV
    import csv
    csv_file = HERE / "exhibitors.csv"
    fields = ["name", "country", "city", "email", "website", "phone",
              "hall_stand", "categories_top", "categories_all", "products", "description"]
    with open(csv_file, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(data)
    print(f"Updated {csv_file}")

    # Rebuild viewer
    import subprocess
    subprocess.run(["python3", str(HERE / "build_viewer.py")])


if __name__ == "__main__":
    main()
