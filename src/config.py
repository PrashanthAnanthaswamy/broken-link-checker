"""
Configuration Module
--------------------
Central configuration for the Broken Link Checker framework.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CheckerConfig:
    """Configuration for the Broken Link Checker."""

    # ── Input ──
    source: str = ""                    # Path or URL to sitemap/CSV
    source_type: str = "auto"           # 'sitemap', 'csv', or 'auto'

    # ── Link Checking ──
    timeout: int = 30                   # HTTP request timeout in seconds
    max_concurrent: int = 10            # Maximum concurrent link checks
    user_agent: str = "BrokenLinkChecker/1.0"
    check_images: bool = True           # Check <img src="..."> tags
    check_scripts: bool = False         # Check <script src="..."> tags
    check_stylesheets: bool = False     # Check <link href="..."> tags
    retry_count: int = 1                # Number of retries for failed requests
    verify_ssl: bool = False             # Verify SSL certificates

    # ── Screenshots ──
    take_screenshots: bool = True       # Capture screenshots of broken pages
    viewport_width: int = 1920
    viewport_height: int = 1080
    full_page_screenshot: bool = True
    screenshot_timeout: int = 30000     # Playwright timeout in ms
    dismiss_cookies: bool = True        # Auto-dismiss cookie consent banners
    cookie_selector: Optional[str] = None  # Custom CSS selector for cookie accept button

    # ── Output ──
    output_dir: str = "reports"         # Directory for HTML reports
    screenshot_dir: str = "screenshots" # Directory for screenshots
    report_filename: Optional[str] = None  # Custom report filename

    # ── Logging ──
    log_level: str = "INFO"
    verbose: bool = False
