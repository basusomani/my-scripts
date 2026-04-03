"""
Dealsuite M&A Advisor Scraper (Fixed)
======================================
Run in Terminal:
    pip3 install playwright
    playwright install chromium
    python3 dealsuite_scraper.py
"""

import csv
import time
from playwright.sync_api import sync_playwright

BASE_URL = "https://www.dealsuite.com/en/network/ma-advisory-firms"
OUTPUT_FILE = "dealsuite_ma_advisors.csv"
HEADLESS = False
PAGE_DELAY = 2.5

COUNTRIES = [
    "", # main listing (all countries)
    "netherlands", "united-kingdom", "germany", "france", "spain",
    "united-states", "denmark", "switzerland", "belgium", "sweden",
    "norway", "finland", "austria", "italy", "portugal", "poland",
    "czech-republic", "hungary", "romania", "china", "india",
    "australia", "canada", "ireland", "luxembourg", "singapore",
]

def slug_to_name(slug):
    """Convert URL slug like 'jm-corporate-finance' to 'JM Corporate Finance'."""
    return " ".join(word.capitalize() for word in slug.replace("-", " ").split())

def scrape_page(page):
    """Extract all firm names from the current page using the correct selector."""
    firms = []

    try:
        page.wait_for_selector("#explore-companies li", timeout=10000)
    except:
        return firms

    links = page.query_selector_all("#explore-companies li a[href*='/en/company/']")

    seen_on_page = set()
    for link in links:
        href = link.get_attribute("href") or ""
        if "/en/company/" not in href:
            continue

        slug = href.split("/en/company/")[-1].strip("/")
        if not slug or slug in seen_on_page:
            continue
        seen_on_page.add(slug)

        # Try to get the actual displayed name first
        name = None
        name_el = link.query_selector("div.flex.flex-col.desktop-only")
        if name_el:
            name = name_el.inner_text().strip().split("\n")[0].strip()

        # Fall back to converting the URL slug
        if not name:
            name = slug_to_name(slug)

        if name:
            firms.append(name)

    return firms


def scrape_country(page, country_slug):
    """Scrape all paginated pages for one country."""
    results = []
    label = country_slug.replace("-", " ").title() if country_slug else "All Countries"
    base = f"{BASE_URL}/{country_slug}" if country_slug else BASE_URL

    print(f"\n  📂 {label}")
    page_num = 1

    while True:
        url = base if page_num == 1 else f"{base}?page={page_num}"
        try:
            page.goto(url, wait_until="networkidle", timeout=30000)
            time.sleep(PAGE_DELAY)
        except Exception as e:
            print(f"    Error loading page {page_num}: {e}")
            break

        if page.url.rstrip("/") == BASE_URL.rstrip("/") and page_num == 1 and country_slug:
            print(f"    (no page found, skipping)")
            break

        firms = scrape_page(page)

        if not firms:
            if page_num == 1:
                print(f"    (no firms found)")
            break

        for firm in firms:
            results.append({"Firm Name": firm, "Country": label})

        print(f"    Page {page_num}: {len(firms)} firms")

        # Try next page
        next_url = f"{base}?page={page_num + 1}"
        page.goto(next_url, wait_until="networkidle", timeout=30000)
        time.sleep(PAGE_DELAY)
        next_firms = scrape_page(page)
        if next_firms:
            for firm in next_firms:
                results.append({"Firm Name": firm, "Country": label})
            print(f"    Page {page_num + 1}: {len(next_firms)} firms")
            page_num += 2
        else:
            break

    return results


def main():
    all_results = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        )
        page = context.new_page()

        print("=" * 55)
        print("  Dealsuite M&A Advisor Scraper")
        print("=" * 55)

        for country_slug in COUNTRIES:
            results = scrape_country(page, country_slug)
            all_results.extend(results)

        browser.close()

    # Deduplicate by firm name
    seen = set()
    unique = []
    for row in all_results:
        key = row["Firm Name"].lower().strip()
        if key not in seen:
            seen.add(key)
            unique.append(row)

    unique.sort(key=lambda x: x["Firm Name"].lower())

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["Firm Name", "Country"])
        writer.writeheader()
        writer.writerows(unique)

    print("\n" + "=" * 55)
    print(f"  ✅ Done! {len(unique)} unique firms saved.")
    print(f"  📄 Output: {OUTPUT_FILE}")
    print("=" * 55)


if __name__ == "__main__":
    main()
