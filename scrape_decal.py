#!/usr/bin/env python3
"""
Georgia DECAL Daycare Safety Database Scraper

Scrapes inspection reports, violations, and incidents from Georgia's
Department of Early Care and Learning (DECAL) provider database.

Focuses on metro Atlanta area counties.

Features:
- Zip code to county mapping for identifying metro Atlanta providers
- Provider ID scanning to discover providers
- Inspection report parsing with safety concern flagging
"""

import csv
import time
import re
from datetime import datetime
from typing import Optional
import requests
from bs4 import BeautifulSoup

# Metro Atlanta counties (29-county metro area)
METRO_ATLANTA_COUNTIES = [
    "Barrow", "Bartow", "Butts", "Carroll", "Cherokee", "Clayton", "Cobb",
    "Coweta", "Dawson", "DeKalb", "Douglas", "Fayette", "Forsyth", "Fulton",
    "Gwinnett", "Hall", "Haralson", "Heard", "Henry", "Jasper", "Lamar",
    "Meriwether", "Morgan", "Newton", "Paulding", "Pickens", "Pike",
    "Rockdale", "Spalding", "Walton"
]

# Zip code to county mapping for metro Atlanta area
ZIP_TO_COUNTY = {
    # Fulton County
    "30301": "Fulton", "30302": "Fulton", "30303": "Fulton", "30304": "Fulton", "30305": "Fulton",
    "30306": "Fulton", "30308": "Fulton", "30309": "Fulton", "30310": "Fulton",
    "30311": "Fulton", "30312": "Fulton", "30313": "Fulton", "30314": "Fulton", "30315": "Fulton",
    "30318": "Fulton", "30324": "Fulton", "30326": "Fulton", "30327": "Fulton", "30328": "Fulton",
    "30331": "Fulton", "30332": "Fulton", "30334": "Fulton", "30336": "Fulton", "30337": "Fulton",
    "30342": "Fulton", "30344": "Fulton", "30349": "Fulton", "30350": "Fulton", "30363": "Fulton",
    "30075": "Fulton", "30076": "Fulton", "30077": "Fulton",  # Roswell
    # DeKalb County
    "30002": "DeKalb", "30021": "DeKalb", "30030": "DeKalb", "30032": "DeKalb", "30033": "DeKalb",
    "30034": "DeKalb", "30035": "DeKalb", "30037": "DeKalb", "30038": "DeKalb", "30058": "DeKalb",
    "30079": "DeKalb", "30083": "DeKalb", "30084": "DeKalb", "30087": "DeKalb", "30088": "DeKalb",
    "30307": "DeKalb", "30316": "DeKalb", "30317": "DeKalb", "30319": "DeKalb", "30322": "DeKalb",
    "30329": "DeKalb", "30338": "DeKalb", "30340": "DeKalb", "30341": "DeKalb", "30345": "DeKalb",
    "30346": "DeKalb", "30360": "DeKalb",
    # Cobb County
    "30060": "Cobb", "30062": "Cobb", "30064": "Cobb", "30066": "Cobb", "30067": "Cobb",
    "30068": "Cobb", "30080": "Cobb", "30082": "Cobb", "30106": "Cobb", "30126": "Cobb",
    "30127": "Cobb", "30144": "Cobb", "30152": "Cobb", "30168": "Cobb", "30339": "Cobb",
    # Gwinnett County
    "30017": "Gwinnett", "30019": "Gwinnett", "30024": "Gwinnett", "30043": "Gwinnett",
    "30044": "Gwinnett", "30045": "Gwinnett", "30046": "Gwinnett", "30047": "Gwinnett",
    "30052": "Gwinnett", "30071": "Gwinnett", "30078": "Gwinnett", "30091": "Gwinnett",
    "30092": "Gwinnett", "30093": "Gwinnett", "30095": "Gwinnett", "30096": "Gwinnett",
    "30097": "Gwinnett", "30099": "Gwinnett", "30518": "Gwinnett", "30519": "Gwinnett",
    # Clayton County
    "30236": "Clayton", "30237": "Clayton", "30238": "Clayton", "30250": "Clayton",
    "30260": "Clayton", "30274": "Clayton", "30297": "Clayton", "30298": "Clayton",
    "30354": "Clayton",
    # Henry County
    "30228": "Henry", "30233": "Henry", "30248": "Henry", "30252": "Henry", "30253": "Henry",
    "30273": "Henry", "30281": "Henry", "30288": "Henry",
    # Cherokee County
    "30102": "Cherokee", "30107": "Cherokee", "30114": "Cherokee", "30115": "Cherokee",
    "30142": "Cherokee", "30183": "Cherokee", "30188": "Cherokee", "30189": "Cherokee",
    # Forsyth County
    "30004": "Forsyth", "30028": "Forsyth", "30040": "Forsyth", "30041": "Forsyth",
    # Douglas County
    "30122": "Douglas", "30134": "Douglas", "30135": "Douglas",
    # Fayette County
    "30214": "Fayette", "30215": "Fayette", "30269": "Fayette",
    # Rockdale County
    "30012": "Rockdale", "30013": "Rockdale", "30094": "Rockdale",
    # Newton County
    "30014": "Newton", "30016": "Newton", "30054": "Newton", "30055": "Newton", "30056": "Newton",
    # Coweta County
    "30263": "Coweta", "30265": "Coweta", "30276": "Coweta", "30277": "Coweta",
    # Hall County
    "30501": "Hall", "30503": "Hall", "30504": "Hall", "30506": "Hall", "30507": "Hall",
    "30542": "Hall",
    # Paulding County
    "30132": "Paulding", "30141": "Paulding", "30157": "Paulding",
    # Carroll County
    "30116": "Carroll", "30117": "Carroll", "30118": "Carroll", "30180": "Carroll",
    # Bartow County
    "30103": "Bartow", "30120": "Bartow", "30121": "Bartow", "30145": "Bartow",
    # Barrow County
    "30620": "Barrow", "30680": "Barrow",
    # Walton County
    "30025": "Walton", "30052": "Walton", "30655": "Walton", "30656": "Walton",
    # Spalding County
    "30223": "Spalding", "30224": "Spalding",
    # Dawson County
    "30534": "Dawson",
    # Pickens County
    "30143": "Pickens", "30148": "Pickens",
}

# Base URLs
BASE_URL = "https://families.decal.ga.gov"
PROVIDER_SEARCH_URL = f"{BASE_URL}/childcare"
PROVIDER_DETAIL_URL = f"{BASE_URL}/childcare/detail"

# Report types that indicate safety concerns
CONCERNING_REPORT_TYPES = [
    "complaint",
    "incident",
    "investigation",
    "adverse action",
    "corrective action"
]


class DECALScraper:
    """Scraper for Georgia DECAL childcare provider data."""

    def __init__(self, delay: float = 1.0):
        """
        Initialize scraper.

        Args:
            delay: Seconds to wait between requests (be respectful to the server)
        """
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (compatible; DaycareSafetyResearch/1.0)"
        })
        self.delay = delay
        self.providers = []
        self.violations = []

    def _get_page(self, url: str) -> Optional[BeautifulSoup]:
        """Fetch a page and return parsed BeautifulSoup object."""
        try:
            time.sleep(self.delay)
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            return BeautifulSoup(response.text, "lxml")
        except requests.RequestException as e:
            print(f"Error fetching {url}: {e}")
            return None

    def search_providers_by_county(self, county: str) -> list[dict]:
        """
        Search for providers in a specific county.

        Note: DECAL uses ASP.NET postbacks which makes direct scraping complex.
        This is a simplified version that demonstrates the approach.
        """
        providers = []

        # The DECAL site uses complex postback forms
        # For a production scraper, you'd need to:
        # 1. Use Selenium/Playwright for JavaScript rendering, OR
        # 2. Reverse-engineer the ASP.NET viewstate/postback params

        # For now, we'll demonstrate with direct provider ID access
        # Real implementation would iterate through search results

        print(f"Searching providers in {county} County...")
        return providers

    def get_county_from_zip(self, zip_code: str) -> Optional[str]:
        """Get county name from zip code using the ZIP_TO_COUNTY mapping."""
        return ZIP_TO_COUNTY.get(zip_code)

    def get_provider_details(self, provider_id: int) -> Optional[dict]:
        """
        Get details for a specific provider including inspection history.

        Args:
            provider_id: The DECAL provider ID number

        Returns:
            Dictionary with provider info and inspections
        """
        url = f"{PROVIDER_DETAIL_URL}/{provider_id}"
        soup = self._get_page(url)

        if not soup:
            return None

        provider = {
            "id": provider_id,
            "url": url,
            "name": "",
            "address": "",
            "county": "",
            "zip_code": "",
            "status": "",
            "quality_rating": "",
            "licensed_capacity": "",
            "inspections": []
        }

        # Get page text for parsing
        page_text = soup.get_text(" ", strip=True)

        # Check if this is a valid provider page
        if len(page_text) < 500 or "provider not found" in page_text.lower():
            return None

        # Extract provider name - best method: look for the specific span ID
        name_elem = soup.find("span", id="Content_Main_lblFacilityName")
        if name_elem:
            provider["name"] = name_elem.get_text(strip=True)

        # Fallback: look for div.pull-left inside panel-heading
        if not provider["name"]:
            panel_heading = soup.find("div", class_="panel-heading")
            if panel_heading:
                pull_left = panel_heading.find("div", class_="pull-left")
                if pull_left:
                    provider["name"] = pull_left.get_text(strip=True)

        # Another fallback: look for text before CCLC in panel-heading
        if not provider["name"]:
            for elem in soup.find_all(["h1", "h2", "h3", "div"]):
                text = elem.get_text(strip=True)
                if "CCLC-" in text:
                    name = re.sub(r'\s*CCLC-\d+\s*', '', text).strip()
                    if name and len(name) > 2 and "Child Care" not in name:
                        provider["name"] = name
                        break

        # Extract address and zip code
        # Look for Georgia address pattern
        addr_match = re.search(r'(\d+[^,]+,\s*[^,]+,\s*GA\s*(\d{5})(?:-\d{4})?)', page_text)
        if addr_match:
            provider["address"] = addr_match.group(1)
            provider["zip_code"] = addr_match.group(2)
            provider["county"] = self.get_county_from_zip(addr_match.group(2)) or ""

        # If no address found, try to find zip code alone
        if not provider["zip_code"]:
            zip_match = re.search(r'\b(\d{5})(?:-\d{4})?\b', page_text)
            if zip_match:
                provider["zip_code"] = zip_match.group(1)
                provider["county"] = self.get_county_from_zip(zip_match.group(1)) or ""

        # Parse address from dedicated element if not found
        if not provider["address"]:
            addr_elem = soup.find("address") or soup.find(class_=re.compile(r"address", re.I))
            if addr_elem:
                provider["address"] = addr_elem.get_text(" ", strip=True)

        # Look for quality rating
        rating_elem = soup.find(string=re.compile(r"quality.*rat", re.I))
        if rating_elem:
            provider["quality_rating"] = rating_elem.strip()

        # Look for compliance status
        status_elem = soup.find(string=re.compile(r"standing|compliance", re.I))
        if status_elem:
            provider["status"] = status_elem.strip()

        # Parse inspection reports table
        # Look for table rows containing inspection data
        tables = soup.find_all("table")
        for table in tables:
            rows = table.find_all("tr")
            for row in rows:
                cells = row.find_all(["td", "th"])
                row_text = " ".join(c.get_text(strip=True) for c in cells).lower()

                # Check if this looks like an inspection row
                if any(rt in row_text for rt in ["licensing", "complaint", "incident", "monitoring", "investigation"]):
                    inspection = self._parse_inspection_row(row, provider_id)
                    if inspection:
                        provider["inspections"].append(inspection)

        return provider

    def _parse_inspection_row(self, row, provider_id: int) -> Optional[dict]:
        """Parse a table row containing inspection data."""
        cells = row.find_all("td")
        if len(cells) < 2:
            return None

        inspection = {
            "provider_id": provider_id,
            "date": "",
            "type": "",
            "status": "",
            "is_concerning": False
        }

        # Extract text from cells
        cell_texts = [c.get_text(strip=True) for c in cells]
        full_text = " ".join(cell_texts).lower()

        # Try to find date (various formats)
        date_patterns = [
            r"\d{1,2}/\d{1,2}/\d{4}",
            r"\d{4}-\d{2}-\d{2}",
            r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{1,2},? \d{4}"
        ]
        for pattern in date_patterns:
            match = re.search(pattern, full_text, re.I)
            if match:
                inspection["date"] = match.group()
                break

        # Determine report type
        for cell_text in cell_texts:
            text_lower = cell_text.lower()
            if "complaint" in text_lower:
                inspection["type"] = "Complaint Investigation"
                inspection["is_concerning"] = True
            elif "incident" in text_lower:
                inspection["type"] = "Incident Investigation"
                inspection["is_concerning"] = True
            elif "adverse" in text_lower:
                inspection["type"] = "Adverse Action"
                inspection["is_concerning"] = True
            elif "licensing study" in text_lower:
                inspection["type"] = "Licensing Study"
            elif "monitoring" in text_lower:
                inspection["type"] = "Monitoring Visit"
            elif "follow" in text_lower:
                inspection["type"] = "Follow-up Visit"

        # Check for completion status
        if "completed" in full_text:
            inspection["status"] = "Completed"

        return inspection if inspection["type"] else None

    def get_inspection_details(self, inspection_url: str) -> Optional[dict]:
        """
        Get detailed violation information from an inspection report.

        This would parse individual inspection report pages for:
        - Specific violations found
        - Severity levels
        - Corrective actions required
        - Resolution status
        """
        soup = self._get_page(inspection_url)
        if not soup:
            return None

        details = {
            "violations": [],
            "corrective_actions": [],
            "findings": ""
        }

        # Look for violation sections
        # The exact structure depends on DECAL's page format
        violation_sections = soup.find_all(string=re.compile(r"not met|violation|non-?compliance", re.I))

        for section in violation_sections:
            parent = section.find_parent(["div", "tr", "li"])
            if parent:
                details["violations"].append(parent.get_text(" ", strip=True))

        return details

    def scan_provider_ids(self, start_id: int, end_id: int, metro_only: bool = True) -> list[dict]:
        """
        Scan a range of provider IDs to discover providers.

        Args:
            start_id: Starting provider ID
            end_id: Ending provider ID (exclusive)
            metro_only: If True, only return providers in metro Atlanta counties

        Returns:
            List of provider info dictionaries
        """
        found_providers = []
        total = end_id - start_id

        print(f"Scanning provider IDs {start_id} to {end_id}...")

        for i, pid in enumerate(range(start_id, end_id)):
            if (i + 1) % 50 == 0:
                print(f"  Progress: {i + 1}/{total} ({len(found_providers)} found)")

            provider = self.get_provider_details(pid)

            if provider:
                is_metro = provider.get("county") in METRO_ATLANTA_COUNTIES

                if not metro_only or is_metro:
                    found_providers.append(provider)
                    county_str = provider.get("county") or "Unknown County"
                    print(f"  Found: {provider['name'][:40]} ({county_str})")

        print(f"Scan complete. Found {len(found_providers)} providers.")
        return found_providers

    def discover_metro_providers(self, id_ranges: list[tuple] = None) -> list[int]:
        """
        Discover provider IDs in metro Atlanta by scanning ID ranges.

        Args:
            id_ranges: List of (start, end) tuples to scan. If None, uses default ranges.

        Returns:
            List of discovered provider IDs
        """
        if id_ranges is None:
            # Default ranges based on known provider IDs
            id_ranges = [
                (1, 100),
                (3200, 3400),
                (4000, 4200),
                (12800, 13000),
                (13600, 13800),
                (27100, 27300),
                (39000, 39300),
                (62200, 62400),
            ]

        all_ids = []

        for start, end in id_ranges:
            providers = self.scan_provider_ids(start, end, metro_only=True)
            for p in providers:
                self.providers.append(p)
                all_ids.append(p["id"])

        return all_ids

    def scrape_metro_atlanta(self, sample_ids: list[int] = None, discover: bool = False):
        """
        Scrape providers in metro Atlanta area.

        Args:
            sample_ids: Optional list of specific provider IDs to scrape
                       (useful for testing)
            discover: If True, scan ID ranges to discover providers
        """
        if discover:
            print("Discovering metro Atlanta providers by scanning ID ranges...")
            print("This may take a while...")
            self.discover_metro_providers()
            print(f"\nDiscovered {len(self.providers)} metro Atlanta providers")
        elif sample_ids:
            print(f"Scraping {len(sample_ids)} sample providers...")
            for pid in sample_ids:
                provider = self.get_provider_details(pid)
                if provider:
                    self.providers.append(provider)
                    county_str = provider.get("county") or "Unknown"
                    print(f"  Found: {provider['name']} ({county_str}) - {len(provider['inspections'])} inspections")
        else:
            # Full scrape would iterate through county searches
            for county in METRO_ATLANTA_COUNTIES:
                county_providers = self.search_providers_by_county(county)
                self.providers.extend(county_providers)

    def export_to_csv(self, output_file: str = "daycare_safety_data.csv"):
        """Export collected data to CSV file."""
        if not self.providers:
            print("No data to export!")
            return

        # Flatten data for CSV export
        rows = []
        for provider in self.providers:
            for inspection in provider.get("inspections", []):
                rows.append({
                    "provider_id": provider["id"],
                    "provider_name": provider["name"],
                    "address": provider["address"],
                    "zip_code": provider.get("zip_code", ""),
                    "county": provider.get("county", ""),
                    "quality_rating": provider.get("quality_rating", ""),
                    "compliance_status": provider.get("status", ""),
                    "inspection_date": inspection.get("date", ""),
                    "inspection_type": inspection.get("type", ""),
                    "inspection_status": inspection.get("status", ""),
                    "is_concerning": inspection.get("is_concerning", False),
                    "provider_url": provider["url"]
                })

            # If provider has no inspections, still include basic info
            if not provider.get("inspections"):
                rows.append({
                    "provider_id": provider["id"],
                    "provider_name": provider["name"],
                    "address": provider["address"],
                    "zip_code": provider.get("zip_code", ""),
                    "county": provider.get("county", ""),
                    "quality_rating": provider.get("quality_rating", ""),
                    "compliance_status": provider.get("status", ""),
                    "inspection_date": "",
                    "inspection_type": "",
                    "inspection_status": "",
                    "is_concerning": False,
                    "provider_url": provider["url"]
                })

        if not rows:
            print("No rows to export!")
            return

        # Write CSV
        fieldnames = list(rows[0].keys())
        with open(output_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

        print(f"Exported {len(rows)} rows to {output_file}")
        return output_file


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Georgia DECAL Daycare Safety Database Scraper"
    )
    parser.add_argument(
        "--discover",
        action="store_true",
        help="Discover providers by scanning ID ranges (slower but finds more providers)"
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay between requests in seconds (default: 1.0)"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="daycare_safety_data.csv",
        help="Output CSV filename (default: daycare_safety_data.csv)"
    )
    args = parser.parse_args()

    print("=" * 60)
    print("Georgia DECAL Daycare Safety Database Scraper")
    print("=" * 60)
    print()

    # Initialize scraper
    scraper = DECALScraper(delay=args.delay)

    # Sample provider IDs from metro Atlanta for testing
    # These are real IDs found in the DECAL system
    sample_ids = [
        39820,   # The Children's Courtyard - Stockbridge (Henry County)
        39118,   # Dahjia's Learning Academy and Daycare
        3243,    # Kinder World Daycare And Learning Center
        62227,   # Baby Love Daycare and Learning Center Academy INC.
        27152,   # The Atlanta Academy
        12859,   # Sydney's Pampered Peach Daycare
        4005,    # Early Learners Daycare
        39036,   # Country Kids Daycare
        13668,   # Children's Delight Daycare & Learning Center
    ]

    if args.discover:
        print("Discovery mode enabled - scanning ID ranges for metro Atlanta providers")
        print("This may take 30-60 minutes depending on the ID ranges...")
        print()
    else:
        print("Using sample provider IDs. Use --discover to scan for more providers.")
        print()

    # Scrape providers
    if args.discover:
        scraper.scrape_metro_atlanta(discover=True)
    else:
        scraper.scrape_metro_atlanta(sample_ids=sample_ids)

    # Export to CSV
    output_file = scraper.export_to_csv(args.output)

    # Print summary
    print()
    print("=" * 60)
    print("Scraping complete!")
    if output_file:
        print(f"Data saved to: {output_file}")
        print(f"Total providers: {len(scraper.providers)}")

        # Count concerning inspections
        total_inspections = 0
        concerning = 0
        for p in scraper.providers:
            for insp in p.get("inspections", []):
                total_inspections += 1
                if insp.get("is_concerning"):
                    concerning += 1

        print(f"Total inspections: {total_inspections}")
        print(f"Concerning reports: {concerning}")
    print("=" * 60)


if __name__ == "__main__":
    main()
