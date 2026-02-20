"""
Screenshot Capture Module
-------------------------
Uses Playwright to capture screenshots of pages containing broken links,
with the broken link elements highlighted in red.
"""

import os
import re
import logging
from typing import List, Optional
from dataclasses import dataclass
from playwright.sync_api import sync_playwright, Browser, Page, TimeoutError as PlaywrightTimeout

logger = logging.getLogger(__name__)


@dataclass
class ScreenshotResult:
    """Result of a screenshot capture."""
    page_url: str
    screenshot_path: str
    success: bool
    error_message: Optional[str] = None


class ScreenshotCapture:
    """Captures screenshots with broken links highlighted."""

    # Common cookie consent button selectors (tried in order)
    DEFAULT_COOKIE_SELECTORS = [
        "#onetrust-accept-btn-handler",                    # OneTrust
        "#accept-cookie-notification",                     # Generic
        "button[data-testid='cookie-accept']",             # data-testid pattern
        "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",  # Cookiebot
        ".cc-accept",                                      # Cookie Consent (Osano)
        "#cookie-accept",                                  # Generic id
        "button.accept-cookies",                           # Generic class
        "[aria-label='Accept cookies']",                   # Aria label
        "[aria-label='Accept all cookies']",               # Aria label variant
        "button:has-text('Accept All Cookies')",           # Text match
        "button:has-text('Accept All')",                   # Text match
        "button:has-text('Accept Cookies')",               # Text match
        "button:has-text('I Accept')",                     # Text match
        "button:has-text('Got it')",                       # Text match
        "button:has-text('Agree')",                        # Text match
    ]

    HIGHLIGHT_CSS = """
    .blc-broken-link-highlight {
        outline: 4px solid #FF0000 !important;
        outline-offset: 3px !important;
        background-color: rgba(255, 0, 0, 0.15) !important;
        position: relative !important;
        z-index: 9999 !important;
    }
    .blc-broken-link-highlight::after {
        content: "BROKEN LINK (" attr(data-blc-status) ")" !important;
        position: absolute !important;
        top: -28px !important;
        left: 0 !important;
        background-color: #FF0000 !important;
        color: white !important;
        font-size: 11px !important;
        font-weight: bold !important;
        padding: 2px 8px !important;
        border-radius: 3px !important;
        white-space: nowrap !important;
        z-index: 10000 !important;
        font-family: Arial, sans-serif !important;
        letter-spacing: 0.5px !important;
    }
    .blc-broken-link-badge {
        position: fixed !important;
        top: 10px !important;
        right: 10px !important;
        background-color: #FF0000 !important;
        color: white !important;
        font-size: 14px !important;
        font-weight: bold !important;
        padding: 10px 16px !important;
        border-radius: 8px !important;
        z-index: 99999 !important;
        font-family: Arial, sans-serif !important;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3) !important;
    }
    """

    def __init__(
        self,
        output_dir: str = "screenshots",
        viewport_width: int = 1920,
        viewport_height: int = 1080,
        full_page: bool = True,
        timeout: int = 30000,
        cookie_selectors: Optional[List[str]] = None,
        dismiss_cookies: bool = True,
    ):
        self.output_dir = os.path.abspath(output_dir)
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.full_page = full_page
        self.timeout = timeout
        self.dismiss_cookies = dismiss_cookies
        # Use custom selectors if provided, otherwise use defaults
        self.cookie_selectors = cookie_selectors if cookie_selectors else self.DEFAULT_COOKIE_SELECTORS
        os.makedirs(self.output_dir, exist_ok=True)

    def capture_pages_with_broken_links(
        self,
        page_results: list,
        progress_callback=None,
    ) -> List[ScreenshotResult]:
        """
        Capture screenshots for all pages that have broken links.

        Args:
            page_results: List of PageResult objects from LinkChecker.
            progress_callback: Optional callback(current, total, url).

        Returns:
            List of ScreenshotResult objects.
        """
        # Filter pages that have broken links
        pages_with_issues = [pr for pr in page_results if pr.broken_links]

        if not pages_with_issues:
            logger.info("No broken links found — no screenshots needed.")
            return []

        total = len(pages_with_issues)
        logger.info(f"Capturing screenshots for {total} pages with broken links")

        results = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": self.viewport_width, "height": self.viewport_height},
                ignore_https_errors=True,
            )

            for i, page_result in enumerate(pages_with_issues):
                if progress_callback:
                    progress_callback(i + 1, total, page_result.page_url)

                logger.info(f"[{i+1}/{total}] Screenshotting: {page_result.page_url}")

                result = self._capture_single_page(
                    context, page_result.page_url, page_result.broken_links
                )
                results.append(result)

            context.close()
            browser.close()

        return results

    def _capture_single_page(
        self,
        context,
        page_url: str,
        broken_links: list,
    ) -> ScreenshotResult:
        """Capture a screenshot of a single page with broken links highlighted."""
        # Generate filename from URL
        filename = self._url_to_filename(page_url)
        screenshot_path = os.path.join(self.output_dir, filename)

        page = context.new_page()

        try:
            # Navigate to page — use 'domcontentloaded' for faster initial load,
            # then wait separately for dynamic content and cookie banners
            page.goto(page_url, wait_until="domcontentloaded", timeout=self.timeout)

            # Wait for page to stabilize
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except PlaywrightTimeout:
                logger.debug("  Network did not go idle within 15s, continuing anyway")

            # Wait for cookie banner to appear (they often load after a delay)
            page.wait_for_timeout(2000)

            # Dismiss cookie consent banner if present
            if self.dismiss_cookies:
                self._dismiss_cookie_banner(page)

            # Inject highlight CSS
            page.add_style_tag(content=self.HIGHLIGHT_CSS)

            # Highlight broken link elements
            broken_count = self._highlight_broken_links(page, broken_links)

            # Add a badge showing the count of broken links
            page.evaluate(f"""() => {{
                const badge = document.createElement('div');
                badge.className = 'blc-broken-link-badge';
                badge.textContent = '⚠ {broken_count} Broken Link(s) Found';
                document.body.appendChild(badge);
            }}""")

            # Wait for highlights to render
            page.wait_for_timeout(500)

            # Take screenshot
            page.screenshot(path=screenshot_path, full_page=self.full_page)

            logger.info(f"  Screenshot saved: {screenshot_path}")

            return ScreenshotResult(
                page_url=page_url,
                screenshot_path=screenshot_path,
                success=True,
            )

        except PlaywrightTimeout:
            error_msg = f"Timeout loading page: {page_url}"
            logger.error(f"  {error_msg}")

            # Try to dismiss cookies, highlight, and capture whatever loaded
            try:
                if self.dismiss_cookies:
                    self._dismiss_cookie_banner(page)
                page.add_style_tag(content=self.HIGHLIGHT_CSS)
                self._highlight_broken_links(page, broken_links)
                page.wait_for_timeout(500)
                page.screenshot(path=screenshot_path, full_page=False)
                return ScreenshotResult(
                    page_url=page_url,
                    screenshot_path=screenshot_path,
                    success=True,
                    error_message="Partial page load (timeout)",
                )
            except Exception:
                return ScreenshotResult(
                    page_url=page_url,
                    screenshot_path="",
                    success=False,
                    error_message=error_msg,
                )

        except Exception as e:
            error_msg = f"Error capturing {page_url}: {str(e)}"
            logger.error(f"  {error_msg}")
            return ScreenshotResult(
                page_url=page_url,
                screenshot_path="",
                success=False,
                error_message=error_msg,
            )

        finally:
            page.close()

    def _dismiss_cookie_banner(self, page: Page) -> bool:
        """
        Attempt to dismiss cookie consent banners by clicking accept buttons.
        Tries each configured selector in order; stops after the first successful click.

        Returns:
            True if a cookie banner was dismissed, False otherwise.
        """
        for selector in self.cookie_selectors:
            try:
                locator = page.locator(selector).first
                if locator.is_visible(timeout=2000):
                    locator.click(timeout=3000)
                    logger.info(f"  Cookie banner dismissed via: {selector}")
                    # Wait for the banner to disappear
                    page.wait_for_timeout(1000)
                    return True
            except Exception:
                continue

        # Fallback: try to remove common cookie overlay elements via JS
        try:
            removed = page.evaluate("""() => {
                const overlaySelectors = [
                    '#onetrust-banner-sdk',
                    '#onetrust-consent-sdk',
                    '.onetrust-pc-dark-filter',
                    '#cookie-banner',
                    '.cookie-banner',
                    '.cookie-consent',
                    '#cookieConsent',
                    '.cc-window',
                    '#CybotCookiebotDialog',
                    '#CybotCookiebotDialogBodyUnderlay',
                ];
                let count = 0;
                for (const sel of overlaySelectors) {
                    const els = document.querySelectorAll(sel);
                    els.forEach(el => { el.remove(); count++; });
                }
                // Also remove any fixed/sticky overlays that might block the page
                document.querySelectorAll('[class*="cookie"], [id*="cookie"], [class*="consent"], [id*="consent"]').forEach(el => {
                    const style = window.getComputedStyle(el);
                    if (style.position === 'fixed' || style.position === 'sticky') {
                        el.remove();
                        count++;
                    }
                });
                return count;
            }""")
            if removed > 0:
                logger.info(f"  Removed {removed} cookie overlay element(s) via JS fallback")
                page.wait_for_timeout(500)
                return True
        except Exception:
            pass

        logger.debug("  No cookie banner detected")
        return False

    def _highlight_broken_links(self, page: Page, broken_links: list) -> int:
        """Highlight broken link elements on the page. Returns count highlighted."""
        highlighted = 0

        for link_info in broken_links:
            try:
                status = link_info.status_code or "ERR"

                # Strategy 1: Try CSS selector
                if link_info.css_selector:
                    try:
                        locator = page.locator(link_info.css_selector).first
                        if locator.count() > 0:
                            locator.evaluate(
                                f"""(el) => {{
                                    el.classList.add('blc-broken-link-highlight');
                                    el.setAttribute('data-blc-status', '{status}');
                                }}"""
                            )
                            highlighted += 1
                            continue
                    except Exception:
                        pass

                # Strategy 2: Try matching by href/src attribute
                url = link_info.url
                tag = link_info.element_tag
                attr = link_info.attribute

                safe_url = url.replace("'", "\\'")
                try:
                    result = page.evaluate(
                        f"""() => {{
                            const elements = document.querySelectorAll('{tag}[{attr}]');
                            let found = false;
                            for (const el of elements) {{
                                const val = el.getAttribute('{attr}');
                                if (val && (val === '{safe_url}' || '{safe_url}'.endsWith(val) || val.endsWith('{safe_url}'.split('/').pop()))) {{
                                    el.classList.add('blc-broken-link-highlight');
                                    el.setAttribute('data-blc-status', '{status}');
                                    found = true;
                                    break;
                                }}
                            }}
                            return found;
                        }}"""
                    )
                    if result:
                        highlighted += 1
                        continue
                except Exception:
                    pass

                # Strategy 3: Try matching by partial URL
                try:
                    from urllib.parse import urlparse
                    parsed = urlparse(url)
                    path = parsed.path
                    if path:
                        safe_path = path.replace("'", "\\'")
                        result = page.evaluate(
                            f"""() => {{
                                const elements = document.querySelectorAll('{tag}[{attr}*="{safe_path}"]');
                                if (elements.length > 0) {{
                                    elements[0].classList.add('blc-broken-link-highlight');
                                    elements[0].setAttribute('data-blc-status', '{status}');
                                    return true;
                                }}
                                return false;
                            }}"""
                        )
                        if result:
                            highlighted += 1
                except Exception:
                    pass

            except Exception as e:
                logger.debug(f"Could not highlight link {link_info.url}: {e}")

        logger.info(f"  Highlighted {highlighted}/{len(broken_links)} broken links")
        return highlighted

    @staticmethod
    def _url_to_filename(url: str) -> str:
        """Convert a URL to a safe filename."""
        # Remove scheme
        name = re.sub(r"https?://", "", url)
        # Replace non-alphanumeric characters
        name = re.sub(r"[^a-zA-Z0-9]", "_", name)
        # Truncate to a reasonable length
        name = name[:120]
        # Remove trailing underscores
        name = name.rstrip("_")
        return f"{name}.png"
