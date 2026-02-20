# Broken Link Checker Framework

A Python framework that checks all links from web pages (loaded via **Sitemap XML** or **CSV**), detects broken links (404, 5xx, timeouts, etc.), captures **screenshots** with broken links **highlighted in red**, and generates a comprehensive **HTML report**.

---

## Features

- **Dual Input Support** — Load page URLs from a Sitemap XML (local or remote) or a CSV file
- **Async Link Checking** — Validates all `<a>`, `<img>`, `<script>`, and `<link>` elements concurrently
- **Broken Link Detection** — Detects HTTP 4xx, 5xx errors, timeouts, and connection failures
- **Screenshot Capture** — Uses Playwright to take full-page screenshots of affected pages
- **Broken Link Highlighting** — Broken links are outlined in red with status-code badges directly on the screenshot
- **Interactive HTML Report** — Filterable, searchable report with embedded screenshots and a lightbox viewer
- **CLI Interface** — Easy-to-use command-line tool with rich progress bars and colored output

---

## Project Structure

```
broken-link-checker/
├── main.py                     # CLI entry point
├── requirements.txt            # Python dependencies
├── README.md
├── src/
│   ├── __init__.py
│   ├── config.py               # Configuration dataclass
│   ├── url_parser.py           # Parses URLs from Sitemap XML / CSV
│   ├── link_checker.py         # Crawls pages & checks links (async)
│   ├── screenshot_capture.py   # Playwright screenshots with highlights
│   └── report_generator.py     # HTML report generation (Jinja2)
├── inputs/                     # Sample input files
│   ├── sample_sitemap.xml
│   └── sample_urls.csv
├── reports/                    # Generated HTML reports (output)
└── screenshots/                # Captured screenshots (output)
```

---

## Installation

### 1. Install Python Dependencies

```bash
cd broken-link-checker
pip install -r requirements.txt
```

### 2. Install Playwright Browsers

```bash
playwright install chromium
```

---

## Usage

### From a Sitemap URL

```bash
python main.py --source https://www.example.com/sitemap.xml
```

### From a Local Sitemap File

```bash
python main.py --source ./inputs/sample_sitemap.xml --source-type sitemap
```

### From a CSV File

```bash
python main.py --source ./inputs/sample_urls.csv --source-type csv
```

### Skip Screenshots (Faster)

```bash
python main.py --source ./inputs/sample_urls.csv --no-screenshots
```

### Full Options

```bash
python main.py --source ./inputs/sample_urls.csv \
               --source-type csv \
               --timeout 30 \
               --max-concurrent 15 \
               --check-images \
               --check-scripts \
               --retry 2 \
               --viewport-width 1920 \
               --viewport-height 1080 \
               --output-dir ./my_reports \
               --screenshot-dir ./my_screenshots \
               --verbose
```

---

## CLI Options Reference

| Flag | Default | Description |
|------|---------|-------------|
| `--source`, `-s` | *(required)* | Path or URL to sitemap XML or CSV |
| `--source-type`, `-t` | `auto` | Input type: `sitemap`, `csv`, or `auto` |
| `--timeout` | `30` | HTTP request timeout (seconds) |
| `--max-concurrent` | `10` | Max concurrent link checks |
| `--user-agent` | `BrokenLinkChecker/1.0` | Custom User-Agent string |
| `--check-images` | `True` | Check `<img src>` tags |
| `--no-check-images` | | Skip image link checks |
| `--check-scripts` | `False` | Also check `<script src>` tags |
| `--check-stylesheets` | `False` | Also check `<link href>` tags |
| `--retry` | `1` | Retry count for failed requests |
| `--no-screenshots` | | Skip Playwright screenshot capture |
| `--viewport-width` | `1920` | Browser viewport width |
| `--viewport-height` | `1080` | Browser viewport height |
| `--no-full-page` | | Capture viewport only, not full page |
| `--output-dir`, `-o` | `reports` | Output directory for HTML reports |
| `--screenshot-dir` | `screenshots` | Directory for screenshots |
| `--report-name` | auto-generated | Custom report filename |
| `--verbose`, `-v` | | Enable verbose logging |
| `--log-level` | `INFO` | Log level: DEBUG, INFO, WARNING, ERROR |

---

## CSV Format

The CSV file should have a header row with a column named one of:
`url`, `URL`, `link`, `webpage`, `page_url`, `page`, `website`, `site_url`

Example:

```csv
url,page_name,category
https://www.example.com,Home Page,main
https://www.example.com/about,About Us,info
https://www.example.com/contact,Contact,info
```

If no matching header is found, the first column is used by default.

---

## GitHub Actions

This project includes a GitHub Actions workflow that runs the broken link checker on a schedule (daily) or on-demand via `workflow_dispatch`. The HTML report is uploaded as a workflow artifact.

To trigger manually: **Actions** > **Broken Link Checker** > **Run workflow**.

---

## HTML Report

The generated report includes:

- **Summary Dashboard** — Total pages, links checked, broken links, duration
- **Broken Links Tab** — Expandable cards per page showing each broken link with URL, anchor text, HTML tag, status code, and error
- **All Pages Tab** — Overview of every page scanned with link counts
- **Screenshots Tab** — Full-page screenshots with broken links highlighted in red
- **Search & Filter** — Filter by URL, text, or HTTP status code
- **Lightbox Viewer** — Click any screenshot to view it full-size

---

## How It Works

1. **URL Parsing** — Reads page URLs from the provided sitemap or CSV
2. **Page Crawling** — Fetches each page and extracts all links (`<a>`, `<img>`, etc.)
3. **Link Validation** — Checks each link using async HTTP HEAD/GET requests with retry logic
4. **Screenshot Capture** — For pages with broken links, Playwright loads the page, injects CSS to highlight broken link elements in red, and captures a full-page screenshot
5. **Report Generation** — All results and screenshots are compiled into a self-contained HTML report
