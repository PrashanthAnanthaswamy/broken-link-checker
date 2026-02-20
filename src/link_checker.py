"""
Link Checker Module
-------------------
Crawls each page, extracts all links (<a>, <img>, <script>, <link>),
and validates them using async HTTP requests.
"""

import asyncio
import aiohttp
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from typing import List, Dict, Optional, Set
from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor
import logging
import time

logger = logging.getLogger(__name__)


@dataclass
class LinkInfo:
    """Represents a single link found on a page."""
    url: str
    anchor_text: str
    element_tag: str  # a, img, script, link, etc.
    attribute: str  # href, src, etc.
    source_page: str  # the page this link was found on
    status_code: Optional[int] = None
    is_broken: bool = False
    error_message: Optional[str] = None
    css_selector: Optional[str] = None  # CSS selector to locate the element
    element_index: int = 0  # index among same-tag elements


@dataclass
class PageResult:
    """Result of checking all links on a single page."""
    page_url: str
    total_links: int = 0
    broken_links: List[LinkInfo] = field(default_factory=list)
    all_links: List[LinkInfo] = field(default_factory=list)
    page_status_code: Optional[int] = None
    page_error: Optional[str] = None
    check_duration: float = 0.0


class LinkChecker:
    """Checks all links on given web pages for broken links."""

    BROKEN_STATUS_CODES = {400, 401, 403, 404, 405, 408, 410, 500, 502, 503, 504}

    def __init__(
        self,
        timeout: int = 30,
        max_concurrent: int = 10,
        user_agent: str = "BrokenLinkChecker/1.0",
        check_images: bool = True,
        check_scripts: bool = False,
        check_stylesheets: bool = False,
        retry_count: int = 1,
        verify_ssl: bool = False,
    ):
        self.timeout = timeout
        self.max_concurrent = max_concurrent
        self.user_agent = user_agent
        self.check_images = check_images
        self.check_scripts = check_scripts
        self.check_stylesheets = check_stylesheets
        self.retry_count = retry_count
        self.verify_ssl = verify_ssl
        self._checked_cache: Dict[str, int] = {}  # url -> status_code

    def check_pages(self, urls: List[str], progress_callback=None) -> List[PageResult]:
        """
        Check all links on the given list of page URLs.

        Args:
            urls: List of page URLs to check.
            progress_callback: Optional callback(current, total, url) for progress updates.

        Returns:
            List of PageResult objects.
        """
        results = []
        total = len(urls)

        for i, url in enumerate(urls):
            logger.info(f"[{i+1}/{total}] Checking page: {url}")
            if progress_callback:
                progress_callback(i + 1, total, url)

            result = self._check_single_page(url)
            results.append(result)

        return results

    def _check_single_page(self, page_url: str) -> PageResult:
        """Check all links on a single page."""
        start_time = time.time()
        result = PageResult(page_url=page_url)

        # Fetch the page
        try:
            response = requests.get(
                page_url,
                timeout=self.timeout,
                headers={"User-Agent": self.user_agent},
                allow_redirects=True,
                verify=self.verify_ssl,
            )
            result.page_status_code = response.status_code

            if response.status_code >= 400:
                result.page_error = f"Page returned HTTP {response.status_code}"
                result.check_duration = time.time() - start_time
                return result

        except requests.RequestException as e:
            result.page_error = str(e)
            result.check_duration = time.time() - start_time
            logger.error(f"Error fetching page {page_url}: {e}")
            return result

        # Parse the page and extract links
        links = self._extract_links(response.text, page_url)
        result.total_links = len(links)

        # Check all extracted links asynchronously
        checked_links = asyncio.run(self._check_links_async(links))
        result.all_links = checked_links
        result.broken_links = [link for link in checked_links if link.is_broken]
        result.check_duration = time.time() - start_time

        logger.info(
            f"  Found {result.total_links} links, "
            f"{len(result.broken_links)} broken "
            f"({result.check_duration:.1f}s)"
        )

        return result

    def _extract_links(self, html: str, page_url: str) -> List[LinkInfo]:
        """Extract all links from the HTML of a page."""
        soup = BeautifulSoup(html, "html.parser")
        links = []
        seen_urls: Set[str] = set()

        # Extract <a href="..."> links
        for idx, tag in enumerate(soup.find_all("a", href=True)):
            abs_url = urljoin(page_url, tag["href"])
            if abs_url in seen_urls or not self._should_check_url(abs_url):
                continue
            seen_urls.add(abs_url)

            text = tag.get_text(strip=True) or tag.get("title", "") or "[no text]"
            selector = self._build_css_selector(tag, idx, "a")

            links.append(LinkInfo(
                url=abs_url,
                anchor_text=text[:200],
                element_tag="a",
                attribute="href",
                source_page=page_url,
                css_selector=selector,
                element_index=idx,
            ))

        # Extract <img src="...">
        if self.check_images:
            for idx, tag in enumerate(soup.find_all("img", src=True)):
                abs_url = urljoin(page_url, tag["src"])
                if abs_url in seen_urls or not self._should_check_url(abs_url):
                    continue
                seen_urls.add(abs_url)

                alt = tag.get("alt", "[image]")
                selector = self._build_css_selector(tag, idx, "img")

                links.append(LinkInfo(
                    url=abs_url,
                    anchor_text=alt[:200],
                    element_tag="img",
                    attribute="src",
                    source_page=page_url,
                    css_selector=selector,
                    element_index=idx,
                ))

        # Extract <script src="...">
        if self.check_scripts:
            for idx, tag in enumerate(soup.find_all("script", src=True)):
                abs_url = urljoin(page_url, tag["src"])
                if abs_url in seen_urls or not self._should_check_url(abs_url):
                    continue
                seen_urls.add(abs_url)

                links.append(LinkInfo(
                    url=abs_url,
                    anchor_text="[script]",
                    element_tag="script",
                    attribute="src",
                    source_page=page_url,
                    css_selector=f"script:nth-of-type({idx+1})",
                    element_index=idx,
                ))

        # Extract <link href="..."> (stylesheets)
        if self.check_stylesheets:
            for idx, tag in enumerate(soup.find_all("link", href=True)):
                abs_url = urljoin(page_url, tag["href"])
                if abs_url in seen_urls or not self._should_check_url(abs_url):
                    continue
                seen_urls.add(abs_url)

                links.append(LinkInfo(
                    url=abs_url,
                    anchor_text=tag.get("rel", ["stylesheet"])[0] if tag.get("rel") else "link",
                    element_tag="link",
                    attribute="href",
                    source_page=page_url,
                    css_selector=f"link:nth-of-type({idx+1})",
                    element_index=idx,
                ))

        return links

    def _build_css_selector(self, tag, idx: int, tag_name: str) -> str:
        """Build a CSS selector that can identify this element on the page."""
        # Try id first
        if tag.get("id"):
            return f"#{tag['id']}"

        # Try unique class combination
        classes = tag.get("class", [])
        if classes:
            class_selector = f"{tag_name}.{'.'.join(classes)}"
            return class_selector

        # Fall back to href/src matching
        href = tag.get("href") or tag.get("src")
        if href:
            safe_href = href.replace('"', '\\"')
            attr = "href" if tag.get("href") else "src"
            return f'{tag_name}[{attr}="{safe_href}"]'

        return f"{tag_name}:nth-of-type({idx+1})"

    async def _check_links_async(self, links: List[LinkInfo]) -> List[LinkInfo]:
        """Check all links concurrently using aiohttp."""
        semaphore = asyncio.Semaphore(self.max_concurrent)
        timeout = aiohttp.ClientTimeout(total=self.timeout)

        async with aiohttp.ClientSession(
            timeout=timeout,
            headers={"User-Agent": self.user_agent},
        ) as session:
            tasks = [self._check_single_link(session, link, semaphore) for link in links]
            return await asyncio.gather(*tasks)

    async def _check_single_link(
        self,
        session: aiohttp.ClientSession,
        link: LinkInfo,
        semaphore: asyncio.Semaphore,
    ) -> LinkInfo:
        """Check a single link and update its status."""
        # Check cache first
        if link.url in self._checked_cache:
            status = self._checked_cache[link.url]
            link.status_code = status
            link.is_broken = status in self.BROKEN_STATUS_CODES
            return link

        async with semaphore:
            for attempt in range(self.retry_count + 1):
                try:
                    # Use HEAD first (faster), fall back to GET if HEAD fails
                    async with session.head(link.url, allow_redirects=True, ssl=False) as resp:
                        link.status_code = resp.status

                        # Some servers don't support HEAD, try GET
                        if resp.status == 405:
                            async with session.get(link.url, allow_redirects=True, ssl=False) as get_resp:
                                link.status_code = get_resp.status

                    link.is_broken = link.status_code in self.BROKEN_STATUS_CODES
                    self._checked_cache[link.url] = link.status_code
                    break

                except asyncio.TimeoutError:
                    link.error_message = "Request timed out"
                    link.is_broken = True
                    if attempt == self.retry_count:
                        link.status_code = 0
                except aiohttp.ClientError as e:
                    link.error_message = str(e)[:200]
                    link.is_broken = True
                    if attempt == self.retry_count:
                        link.status_code = 0
                except Exception as e:
                    link.error_message = f"Unexpected error: {str(e)[:200]}"
                    link.is_broken = True
                    if attempt == self.retry_count:
                        link.status_code = 0

        return link

    @staticmethod
    def _should_check_url(url: str) -> bool:
        """Determine if a URL should be checked."""
        parsed = urlparse(url)

        # Skip non-http schemes
        if parsed.scheme not in ("http", "https"):
            return False

        # Skip common non-page resources
        skip_extensions = {".pdf", ".zip", ".tar", ".gz", ".mp4", ".mp3", ".avi", ".mov"}
        path_lower = parsed.path.lower()
        for ext in skip_extensions:
            if path_lower.endswith(ext):
                return False

        # Skip mailto, tel, javascript links
        if url.startswith(("mailto:", "tel:", "javascript:", "#")):
            return False

        return True
