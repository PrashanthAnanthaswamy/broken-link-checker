"""
URL Parser Module
-----------------
Parses URLs from Sitemap XML files or CSV files.
Supports both local files and remote sitemap URLs.
"""

import csv
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from typing import List, Optional
import logging
import os

logger = logging.getLogger(__name__)


class URLParser:
    """Parses URLs from Sitemap XML or CSV input sources."""

    def __init__(self):
        self.urls: List[str] = []

    def parse(self, source: str, source_type: str = "auto") -> List[str]:
        """
        Parse URLs from the given source.

        Args:
            source: File path or URL to the sitemap/CSV.
            source_type: 'sitemap', 'csv', or 'auto' (auto-detect).

        Returns:
            List of parsed URLs.
        """
        if source_type == "auto":
            source_type = self._detect_source_type(source)

        logger.info(f"Parsing URLs from {source_type}: {source}")

        if source_type == "sitemap":
            self.urls = self._parse_sitemap(source)
        elif source_type == "csv":
            self.urls = self._parse_csv(source)
        else:
            raise ValueError(f"Unknown source type: {source_type}. Use 'sitemap' or 'csv'.")

        logger.info(f"Parsed {len(self.urls)} URLs")
        return self.urls

    def _detect_source_type(self, source: str) -> str:
        """Auto-detect the source type based on file extension or content."""
        lower = source.lower()
        if lower.endswith(".xml") or "sitemap" in lower:
            return "sitemap"
        elif lower.endswith(".csv"):
            return "csv"
        elif lower.startswith("http://") or lower.startswith("https://"):
            return "sitemap"
        else:
            raise ValueError(
                f"Cannot auto-detect source type for '{source}'. "
                "Please specify --source-type as 'sitemap' or 'csv'."
            )

    def _parse_sitemap(self, source: str) -> List[str]:
        """
        Parse URLs from a sitemap XML (supports local files and remote URLs).
        Handles sitemap index files recursively.
        """
        xml_content = self._fetch_content(source)
        soup = BeautifulSoup(xml_content, "lxml-xml")

        urls = []

        # Check if this is a sitemap index file
        sitemap_tags = soup.find_all("sitemap")
        if sitemap_tags:
            logger.info(f"Found sitemap index with {len(sitemap_tags)} child sitemaps")
            for sitemap_tag in sitemap_tags:
                loc = sitemap_tag.find("loc")
                if loc and loc.text.strip():
                    child_urls = self._parse_sitemap(loc.text.strip())
                    urls.extend(child_urls)
        else:
            # Standard sitemap — extract <loc> tags
            loc_tags = soup.find_all("loc")
            for loc in loc_tags:
                url = loc.text.strip()
                if self._is_valid_url(url):
                    urls.append(url)

        return urls

    def _parse_csv(self, source: str) -> List[str]:
        """
        Parse URLs from a CSV file.
        Looks for a column named 'url', 'URL', 'link', 'webpage', or 'page_url'.
        Falls back to the first column if no known header is found.
        """
        content = self._fetch_content(source)
        lines = content.strip().split("\n")

        if not lines:
            logger.warning("CSV file is empty")
            return []

        reader = csv.reader(lines)
        header = next(reader, None)

        if header is None:
            return []

        # Find the URL column
        url_column_names = {"url", "urls", "link", "links", "webpage", "page_url", "page", "website", "site_url"}
        url_col_index = None

        for i, col in enumerate(header):
            if col.strip().lower() in url_column_names:
                url_col_index = i
                break

        if url_col_index is None:
            # Check if the first column header itself looks like a URL
            if self._is_valid_url(header[0].strip()):
                logger.info("No header detected, treating first row as data")
                urls = [header[0].strip()]
                for row in reader:
                    if row and self._is_valid_url(row[0].strip()):
                        urls.append(row[0].strip())
                return urls
            else:
                logger.warning("No URL column found, defaulting to first column")
                url_col_index = 0

        urls = []
        for row in reader:
            if len(row) > url_col_index:
                url = row[url_col_index].strip()
                if self._is_valid_url(url):
                    urls.append(url)

        return urls

    def _fetch_content(self, source: str) -> str:
        """Fetch content from a URL or local file."""
        if source.startswith("http://") or source.startswith("https://"):
            logger.info(f"Fetching remote source: {source}")
            response = requests.get(source, timeout=30, headers={
                "User-Agent": "BrokenLinkChecker/1.0"
            })
            response.raise_for_status()
            return response.text
        else:
            abs_path = os.path.abspath(source)
            logger.info(f"Reading local file: {abs_path}")
            with open(abs_path, "r", encoding="utf-8") as f:
                return f.read()

    @staticmethod
    def _is_valid_url(url: str) -> bool:
        """Check if a string is a valid HTTP/HTTPS URL."""
        try:
            result = urlparse(url)
            return result.scheme in ("http", "https") and bool(result.netloc)
        except Exception:
            return False
