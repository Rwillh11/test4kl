#!/usr/bin/env python3
"""
Georgia DECAL Daycare Safety Database Scraper

Scrapes inspection reports, violations, and incidents from Georgia's
Department of Early Care and Learning (DECAL) provider database.

Focuses on metro Atlanta area counties.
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
            "status": "",
            "quality_rating": "",
            "licensed_capacity": "",
            "inspections": []
        }

        # Parse provider name - try multiple sources
        # Look for h1 or h2 with the actual provider name
        for heading in soup.find_all(["h1", "h2", "h3"]):
            text = heading.get_text(strip=True)
            # Skip generic headings
            if text and text.lower() not in ["child care provider", "find child care provider", ""]:
                if not text.startswith("CCLC") and "inspection" not in text.lower():
                    # Remove license ID suffix (CCLC-XXXXX)
                    text = re.sub(r"CCLC-\d+$", "", text).strip()
                    if text and "find child care" not in text.lower():
                        provider["name"] = text
                        break

        # Try to find name near the license ID
        if not provider["name"]:
            license_elem = soup.find(string=re.compile(r"CCLC-\d+|License", re.I))
            if license_elem:
                parent = license_elem.find_parent(["div", "section"])
                if parent:
                    heading = parent.find(["h1", "h2", "h3", "strong"])
                    if heading:
                        provider["name"] = heading.get_text(strip=True)

        # Fallback: look for any element with provider name pattern
        if not provider["name"]:
            # Look for text that looks like a business name (capitalized words)
            for elem in soup.find_all(["span", "div", "p"]):
                text = elem.get_text(strip=True)
                if (text and len(text) > 5 and len(text) < 100 and
                    any(word in text.lower() for word in ["daycare", "learning", "academy", "center", "childcare", "children"])):
                    provider["name"] = text
                    break

        # Final cleanup: remove license ID from name if present
        if provider["name"]:
            provider["name"] = re.sub(r"CCLC-\d+", "", provider["name"]).strip()

        # Parse address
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

    def scrape_metro_atlanta(self, sample_ids: list[int] = None):
        """
        Scrape providers in metro Atlanta area.

        Args:
            sample_ids: Optional list of specific provider IDs to scrape
                       (useful for testing)
        """
        if sample_ids:
            print(f"Scraping {len(sample_ids)} sample providers...")
            for pid in sample_ids:
                provider = self.get_provider_details(pid)
                if provider:
                    self.providers.append(provider)
                    print(f"  Found: {provider['name']} - {len(provider['inspections'])} inspections")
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
    print("=" * 60)
    print("Georgia DECAL Daycare Safety Database Scraper")
    print("=" * 60)
    print()

    # Initialize scraper
    scraper = DECALScraper(delay=1.5)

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

    print("Note: The DECAL website uses ASP.NET postbacks which require")
    print("special handling. This demo scrapes sample provider pages.")
    print()
    print("For full county-wide scraping, consider:")
    print("  1. Using Selenium/Playwright for JavaScript rendering")
    print("  2. Using the official data export + supplementing with scraping")
    print()

    # Scrape sample providers
    scraper.scrape_metro_atlanta(sample_ids=sample_ids)

    # Export to CSV
    output_file = scraper.export_to_csv("daycare_safety_data.csv")

    print()
    print("=" * 60)
    print("Scraping complete!")
    if output_file:
        print(f"Data saved to: {output_file}")
    print("=" * 60)


if __name__ == "__main__":
    main()
