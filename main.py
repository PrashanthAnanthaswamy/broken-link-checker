#!/usr/bin/env python3
"""
Broken Link Checker — Main Entry Point
=======================================

A framework to check all links from webpages loaded via Sitemap XML or CSV,
identify broken links (404, 5xx, etc.), capture screenshots with broken links
highlighted, and generate a comprehensive HTML report.

Usage:
    # From a sitemap URL
    python main.py --source https://example.com/sitemap.xml

    # From a local sitemap file
    python main.py --source ./inputs/sitemap.xml --source-type sitemap

    # From a CSV file
    python main.py --source ./inputs/urls.csv --source-type csv

    # Full options
    python main.py --source ./inputs/urls.csv \
                   --source-type csv \
                   --timeout 30 \
                   --max-concurrent 15 \
                   --check-images \
                   --no-screenshots \
                   --output-dir ./my_reports \
                   --verbose
"""

import argparse
import logging
import sys
import os
import time
import warnings
from datetime import datetime

import urllib3
from colorama import init, Fore, Style
from tqdm import tqdm

# Suppress SSL warnings when --verify-ssl is not used
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings("ignore", message=".*SSL.*")

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import CheckerConfig
from src.url_parser import URLParser
from src.link_checker import LinkChecker
from src.screenshot_capture import ScreenshotCapture
from src.report_generator import ReportGenerator

# Initialize colorama for cross-platform colored output
init(autoreset=True)


def setup_logging(level: str = "INFO", verbose: bool = False):
    """Configure logging."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s" if verbose else "%(message)s"
    logging.basicConfig(level=log_level, format=fmt, datefmt="%H:%M:%S")


def print_banner():
    """Print a styled banner."""
    banner = f"""
{Fore.CYAN}{Style.BRIGHT}
 ____            _               _     _       _       ____ _               _
| __ ) _ __ ___ | | _____ _ __  | |   (_)_ __ | | __  / ___| |__   ___  ___| | _____ _ __
|  _ \| '__/ _ \| |/ / _ \ '_ \ | |   | | '_ \| |/ / | |   | '_ \ / _ \/ __| |/ / _ \ '__|
| |_) | | | (_) |   <  __/ | | || |___| | | | |   <  | |___| | | |  __/ (__|   <  __/ |
|____/|_|  \___/|_|\_\___|_| |_||_____|_|_| |_|_|\_\  \____|_| |_|\___|\\___|_|\\_\\___|_|
{Style.RESET_ALL}
{Fore.WHITE}  Framework for detecting broken links with screenshot evidence{Style.RESET_ALL}
{Fore.WHITE}  ─────────────────────────────────────────────────────────────{Style.RESET_ALL}
"""
    print(banner)


def parse_arguments() -> CheckerConfig:
    """Parse command-line arguments and return a CheckerConfig."""
    parser = argparse.ArgumentParser(
        description="Broken Link Checker — Detect broken links with screenshot evidence",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --source https://example.com/sitemap.xml
  python main.py --source ./inputs/urls.csv --source-type csv
  python main.py --source ./inputs/sitemap.xml --no-screenshots --verbose
        """,
    )

    # Input
    parser.add_argument(
        "--source", "-s",
        required=True,
        help="Path or URL to sitemap XML or CSV file containing page URLs",
    )
    parser.add_argument(
        "--source-type", "-t",
        choices=["sitemap", "csv", "auto"],
        default="auto",
        help="Type of source input (default: auto-detect)",
    )

    # Link checking
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds (default: 30)")
    parser.add_argument("--max-concurrent", type=int, default=10, help="Max concurrent checks (default: 10)")
    parser.add_argument("--user-agent", default="BrokenLinkChecker/1.0", help="Custom User-Agent string")
    parser.add_argument("--check-images", action="store_true", default=True, help="Check image links (default: True)")
    parser.add_argument("--no-check-images", action="store_true", help="Skip checking image links")
    parser.add_argument("--check-scripts", action="store_true", help="Also check script src links")
    parser.add_argument("--check-stylesheets", action="store_true", help="Also check stylesheet links")
    parser.add_argument("--retry", type=int, default=1, help="Retry count for failed requests (default: 1)")
    parser.add_argument("--verify-ssl", action="store_true", help="Verify SSL certificates (default: skip verification)")

    # Screenshots
    parser.add_argument("--no-screenshots", action="store_true", help="Skip screenshot capture")
    parser.add_argument("--viewport-width", type=int, default=1920, help="Browser viewport width (default: 1920)")
    parser.add_argument("--viewport-height", type=int, default=1080, help="Browser viewport height (default: 1080)")
    parser.add_argument("--no-full-page", action="store_true", help="Capture only viewport, not full page")

    # Cookie consent
    parser.add_argument("--no-dismiss-cookies", action="store_true", help="Do NOT auto-dismiss cookie banners")
    parser.add_argument("--cookie-selector", default=None, help="Custom CSS selector for cookie accept button (e.g. '#onetrust-accept-btn-handler')")

    # Output
    parser.add_argument("--output-dir", "-o", default="reports", help="Output directory for reports (default: reports)")
    parser.add_argument("--screenshot-dir", default="screenshots", help="Directory for screenshots (default: screenshots)")
    parser.add_argument("--report-name", default=None, help="Custom report filename")

    # Logging
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
    parser.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])

    args = parser.parse_args()

    return CheckerConfig(
        source=args.source,
        source_type=args.source_type,
        timeout=args.timeout,
        max_concurrent=args.max_concurrent,
        user_agent=args.user_agent,
        check_images=args.check_images and not args.no_check_images,
        check_scripts=args.check_scripts,
        check_stylesheets=args.check_stylesheets,
        retry_count=args.retry,
        verify_ssl=args.verify_ssl,
        take_screenshots=not args.no_screenshots,
        viewport_width=args.viewport_width,
        viewport_height=args.viewport_height,
        full_page_screenshot=not args.no_full_page,
        screenshot_timeout=args.timeout * 1000,
        dismiss_cookies=not args.no_dismiss_cookies,
        cookie_selector=args.cookie_selector,
        output_dir=args.output_dir,
        screenshot_dir=args.screenshot_dir,
        report_filename=args.report_name,
        log_level=args.log_level,
        verbose=args.verbose,
    )


def run(config: CheckerConfig):
    """Run the full broken link checking pipeline."""
    start_time = time.time()

    # ── Step 1: Parse URLs ──
    print(f"\n{Fore.CYAN}[1/4] Parsing URLs from source...{Style.RESET_ALL}")
    parser = URLParser()
    try:
        urls = parser.parse(config.source, config.source_type)
    except Exception as e:
        print(f"{Fore.RED}ERROR: Failed to parse source: {e}{Style.RESET_ALL}")
        sys.exit(1)

    if not urls:
        print(f"{Fore.YELLOW}No URLs found in the source. Exiting.{Style.RESET_ALL}")
        sys.exit(0)

    print(f"  {Fore.GREEN}Found {len(urls)} URLs to check{Style.RESET_ALL}")
    for i, url in enumerate(urls[:5]):
        print(f"    {Fore.WHITE}{i+1}. {url}{Style.RESET_ALL}")
    if len(urls) > 5:
        print(f"    {Fore.WHITE}... and {len(urls) - 5} more{Style.RESET_ALL}")

    # ── Step 2: Check Links ──
    print(f"\n{Fore.CYAN}[2/4] Checking links on all pages...{Style.RESET_ALL}")
    checker = LinkChecker(
        timeout=config.timeout,
        max_concurrent=config.max_concurrent,
        user_agent=config.user_agent,
        check_images=config.check_images,
        check_scripts=config.check_scripts,
        check_stylesheets=config.check_stylesheets,
        retry_count=config.retry_count,
        verify_ssl=config.verify_ssl,
    )

    progress_bar = tqdm(total=len(urls), desc="  Checking pages", unit="page", colour="cyan")

    def link_progress(current, total, url):
        progress_bar.update(1)
        progress_bar.set_postfix_str(url[:60] + "..." if len(url) > 60 else url)

    page_results = checker.check_pages(urls, progress_callback=link_progress)
    progress_bar.close()

    # Summary
    total_broken = sum(len(pr.broken_links) for pr in page_results)
    total_links = sum(pr.total_links for pr in page_results)
    pages_with_issues = sum(1 for pr in page_results if pr.broken_links)

    print(f"\n  {Fore.WHITE}Links checked: {total_links}{Style.RESET_ALL}")
    if total_broken > 0:
        print(f"  {Fore.RED}Broken links:  {total_broken} across {pages_with_issues} page(s){Style.RESET_ALL}")
    else:
        print(f"  {Fore.GREEN}No broken links found!{Style.RESET_ALL}")

    # ── Step 3: Capture Screenshots ──
    screenshot_results = []
    if config.take_screenshots and total_broken > 0:
        print(f"\n{Fore.CYAN}[3/4] Capturing screenshots with highlighted broken links...{Style.RESET_ALL}")

        # Build custom cookie selector list if user provided one
        cookie_selectors = None
        if config.cookie_selector:
            # Put the user-specified selector first, then keep the defaults as fallback
            cookie_selectors = [config.cookie_selector] + ScreenshotCapture.DEFAULT_COOKIE_SELECTORS

        capturer = ScreenshotCapture(
            output_dir=config.screenshot_dir,
            viewport_width=config.viewport_width,
            viewport_height=config.viewport_height,
            full_page=config.full_page_screenshot,
            timeout=config.screenshot_timeout,
            dismiss_cookies=config.dismiss_cookies,
            cookie_selectors=cookie_selectors,
        )

        pages_needing_ss = [pr for pr in page_results if pr.broken_links]
        ss_bar = tqdm(total=len(pages_needing_ss), desc="  Screenshots", unit="page", colour="yellow")

        def ss_progress(current, total, url):
            ss_bar.update(1)

        screenshot_results = capturer.capture_pages_with_broken_links(
            page_results, progress_callback=ss_progress
        )
        ss_bar.close()

        captured = sum(1 for s in screenshot_results if s.success)
        print(f"  {Fore.GREEN}Captured {captured}/{len(screenshot_results)} screenshots{Style.RESET_ALL}")
    else:
        if not config.take_screenshots:
            print(f"\n{Fore.YELLOW}[3/4] Screenshot capture skipped (--no-screenshots){Style.RESET_ALL}")
        else:
            print(f"\n{Fore.GREEN}[3/4] No broken links — screenshots not needed{Style.RESET_ALL}")

    # ── Step 4: Generate Report ──
    print(f"\n{Fore.CYAN}[4/4] Generating HTML report...{Style.RESET_ALL}")
    reporter = ReportGenerator(output_dir=config.output_dir)
    report_path = reporter.generate(
        page_results=page_results,
        screenshot_results=screenshot_results,
        source_file=config.source,
        report_filename=config.report_filename,
    )

    elapsed = time.time() - start_time
    minutes = int(elapsed // 60)
    seconds = int(elapsed % 60)

    print(f"\n{'='*60}")
    print(f"{Fore.GREEN}{Style.BRIGHT}  DONE!{Style.RESET_ALL}")
    print(f"{'='*60}")
    print(f"  Pages scanned:    {len(urls)}")
    print(f"  Links checked:    {total_links}")
    print(f"  Broken links:     {Fore.RED}{total_broken}{Style.RESET_ALL}")
    print(f"  Pages with issues:{Fore.YELLOW} {pages_with_issues}{Style.RESET_ALL}")
    print(f"  Duration:         {minutes}m {seconds}s" if minutes else f"  Duration:         {seconds}s")
    print(f"  Report:           {Fore.CYAN}{report_path}{Style.RESET_ALL}")
    print(f"{'='*60}\n")

    return report_path


def main():
    """Main entry point."""
    print_banner()
    config = parse_arguments()
    setup_logging(config.log_level, config.verbose)
    run(config)


if __name__ == "__main__":
    main()
