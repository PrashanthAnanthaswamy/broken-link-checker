"""
Report Generator Module
-----------------------
Generates a beautiful, interactive HTML report of the broken link check results.
"""

import os
import json
import base64
import logging
from datetime import datetime
from typing import List, Optional
from jinja2 import Template

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# HTML REPORT TEMPLATE
# ──────────────────────────────────────────────────────────────────────────────

HTML_TEMPLATE = Template(r"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Broken Link Checker Report</title>
    <style>
        :root {
            --bg-primary: #0f172a;
            --bg-secondary: #1e293b;
            --bg-card: #1e293b;
            --bg-card-hover: #334155;
            --text-primary: #f1f5f9;
            --text-secondary: #94a3b8;
            --text-muted: #64748b;
            --accent: #3b82f6;
            --accent-light: #60a5fa;
            --danger: #ef4444;
            --danger-light: #fca5a5;
            --success: #22c55e;
            --success-light: #86efac;
            --warning: #f59e0b;
            --warning-light: #fcd34d;
            --border: #334155;
            --shadow: 0 4px 6px -1px rgba(0,0,0,0.3);
        }

        * { margin: 0; padding: 0; box-sizing: border-box; }

        body {
            font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            background-color: var(--bg-primary);
            color: var(--text-primary);
            line-height: 1.6;
        }

        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 24px;
        }

        /* ── Header ── */
        .header {
            background: linear-gradient(135deg, #1e3a5f 0%, #0f172a 100%);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 40px;
            margin-bottom: 32px;
            box-shadow: var(--shadow);
        }
        .header h1 {
            font-size: 2rem;
            font-weight: 700;
            margin-bottom: 8px;
            color: var(--text-primary);
        }
        .header .subtitle {
            color: var(--text-secondary);
            font-size: 0.95rem;
        }

        /* ── Summary Cards ── */
        .summary-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 20px;
            margin-bottom: 32px;
        }
        .summary-card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 24px;
            text-align: center;
            box-shadow: var(--shadow);
            transition: transform 0.2s;
        }
        .summary-card:hover { transform: translateY(-2px); }
        .summary-card .number {
            font-size: 2.5rem;
            font-weight: 800;
            line-height: 1.2;
        }
        .summary-card .label {
            font-size: 0.85rem;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-top: 8px;
        }
        .number.danger { color: var(--danger); }
        .number.success { color: var(--success); }
        .number.accent { color: var(--accent-light); }
        .number.warning { color: var(--warning); }

        /* ── Tabs ── */
        .tabs {
            display: flex;
            gap: 8px;
            margin-bottom: 24px;
            border-bottom: 2px solid var(--border);
            padding-bottom: 8px;
        }
        .tab-btn {
            background: transparent;
            color: var(--text-secondary);
            border: none;
            padding: 10px 20px;
            font-size: 0.95rem;
            cursor: pointer;
            border-radius: 8px 8px 0 0;
            transition: all 0.2s;
        }
        .tab-btn:hover { color: var(--text-primary); background: var(--bg-secondary); }
        .tab-btn.active {
            color: var(--accent-light);
            background: var(--bg-secondary);
            border-bottom: 2px solid var(--accent);
        }
        .tab-content { display: none; }
        .tab-content.active { display: block; }

        /* ── Filter / Search Bar ── */
        .filter-bar {
            display: flex;
            gap: 12px;
            margin-bottom: 24px;
            flex-wrap: wrap;
            align-items: center;
        }
        .filter-bar input,
        .filter-bar select {
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            color: var(--text-primary);
            padding: 10px 16px;
            border-radius: 8px;
            font-size: 0.9rem;
        }
        .filter-bar input { flex: 1; min-width: 260px; }
        .filter-bar select { min-width: 180px; }

        /* ── Page Result Card ── */
        .page-card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 12px;
            margin-bottom: 20px;
            overflow: hidden;
            box-shadow: var(--shadow);
        }
        .page-card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 20px 24px;
            cursor: pointer;
            transition: background 0.2s;
            flex-wrap: wrap;
            gap: 12px;
        }
        .page-card-header:hover { background: var(--bg-card-hover); }
        .page-url {
            font-weight: 600;
            font-size: 1rem;
            word-break: break-all;
            color: var(--accent-light);
        }
        .page-url a { color: inherit; text-decoration: none; }
        .page-url a:hover { text-decoration: underline; }

        .badge {
            display: inline-flex;
            align-items: center;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 0.78rem;
            font-weight: 700;
            white-space: nowrap;
        }
        .badge-danger { background: rgba(239,68,68,0.15); color: var(--danger-light); }
        .badge-success { background: rgba(34,197,94,0.15); color: var(--success-light); }
        .badge-warning { background: rgba(245,158,11,0.15); color: var(--warning-light); }

        .page-card-body {
            display: none;
            border-top: 1px solid var(--border);
        }
        .page-card.open .page-card-body { display: block; }

        /* ── Broken Link Row ── */
        .link-table {
            width: 100%;
            border-collapse: collapse;
        }
        .link-table th {
            text-align: left;
            padding: 12px 24px;
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 1px;
            color: var(--text-muted);
            background: var(--bg-primary);
            border-bottom: 1px solid var(--border);
        }
        .link-table td {
            padding: 14px 24px;
            font-size: 0.88rem;
            border-bottom: 1px solid var(--border);
            color: var(--text-secondary);
            vertical-align: top;
        }
        .link-table tr:last-child td { border-bottom: none; }
        .link-table tr:hover td { background: rgba(59,130,246,0.05); }
        .link-url {
            color: var(--danger-light);
            word-break: break-all;
            font-family: 'Fira Code', monospace;
            font-size: 0.82rem;
        }
        .link-url a { color: inherit; text-decoration: none; }
        .link-url a:hover { text-decoration: underline; }

        .status-code {
            display: inline-block;
            padding: 2px 10px;
            border-radius: 6px;
            font-weight: 700;
            font-size: 0.82rem;
            font-family: monospace;
        }
        .status-404 { background: rgba(239,68,68,0.2); color: #fca5a5; }
        .status-403 { background: rgba(245,158,11,0.2); color: #fcd34d; }
        .status-500 { background: rgba(168,85,247,0.2); color: #c4b5fd; }
        .status-0 { background: rgba(100,116,139,0.2); color: #94a3b8; }
        .status-other { background: rgba(239,68,68,0.15); color: #fca5a5; }

        /* ── Screenshot ── */
        .screenshot-section {
            padding: 24px;
            border-top: 1px solid var(--border);
            background: var(--bg-primary);
        }
        .screenshot-section h4 {
            font-size: 0.85rem;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 16px;
        }
        .screenshot-container {
            border: 2px solid var(--border);
            border-radius: 8px;
            overflow: hidden;
            max-height: 600px;
            overflow-y: auto;
        }
        .screenshot-container img {
            width: 100%;
            display: block;
        }

        /* ── Stats Row ── */
        .page-stats {
            display: flex;
            gap: 16px;
            padding: 8px 24px 16px;
            flex-wrap: wrap;
        }
        .page-stat {
            font-size: 0.82rem;
            color: var(--text-muted);
        }
        .page-stat strong { color: var(--text-secondary); }

        /* ── Lightbox / Modal ── */
        .modal-overlay {
            display: none;
            position: fixed;
            inset: 0;
            background: rgba(0,0,0,0.85);
            z-index: 10000;
            justify-content: center;
            align-items: center;
            cursor: zoom-out;
        }
        .modal-overlay.active { display: flex; }
        .modal-overlay img {
            max-width: 95vw;
            max-height: 95vh;
            border-radius: 8px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.5);
        }

        /* ── Responsive ── */
        @media (max-width: 768px) {
            .container { padding: 12px; }
            .header { padding: 24px; }
            .header h1 { font-size: 1.5rem; }
            .link-table th, .link-table td { padding: 10px 12px; }
        }

        /* ── Scroll to top ── */
        .scroll-top {
            position: fixed;
            bottom: 24px;
            right: 24px;
            background: var(--accent);
            color: white;
            border: none;
            width: 48px;
            height: 48px;
            border-radius: 50%;
            font-size: 1.4rem;
            cursor: pointer;
            box-shadow: 0 4px 12px rgba(59,130,246,0.4);
            display: none;
            z-index: 9999;
        }
    </style>
</head>
<body>
    <div class="container">
        <!-- Header -->
        <div class="header">
            <h1>&#128269; Broken Link Checker Report</h1>
            <p class="subtitle">
                Generated on {{ report_date }} &mdash; Source: <code>{{ source_file }}</code>
            </p>
        </div>

        <!-- Summary -->
        <div class="summary-grid">
            <div class="summary-card">
                <div class="number accent">{{ total_pages }}</div>
                <div class="label">Pages Scanned</div>
            </div>
            <div class="summary-card">
                <div class="number success">{{ total_links }}</div>
                <div class="label">Total Links Checked</div>
            </div>
            <div class="summary-card">
                <div class="number danger">{{ total_broken }}</div>
                <div class="label">Broken Links</div>
            </div>
            <div class="summary-card">
                <div class="number warning">{{ pages_with_issues }}</div>
                <div class="label">Pages with Issues</div>
            </div>
            <div class="summary-card">
                <div class="number" style="color: var(--text-secondary);">{{ total_duration }}</div>
                <div class="label">Total Duration</div>
            </div>
        </div>

        <!-- Tabs -->
        <div class="tabs">
            <button class="tab-btn active" onclick="switchTab('broken')">Broken Links ({{ total_broken }})</button>
            <button class="tab-btn" onclick="switchTab('all')">All Pages ({{ total_pages }})</button>
            <button class="tab-btn" onclick="switchTab('screenshots')">Screenshots ({{ screenshot_count }})</button>
        </div>

        <!-- Filter Bar -->
        <div class="filter-bar">
            <input type="text" id="searchInput" placeholder="Search by URL, anchor text, or status code..." oninput="filterCards()">
            <select id="statusFilter" onchange="filterCards()">
                <option value="">All Status Codes</option>
                <option value="404">404 - Not Found</option>
                <option value="403">403 - Forbidden</option>
                <option value="500">500 - Server Error</option>
                <option value="502">502 - Bad Gateway</option>
                <option value="503">503 - Unavailable</option>
                <option value="0">Timeout / Error</option>
            </select>
        </div>

        <!-- BROKEN LINKS TAB -->
        <div id="tab-broken" class="tab-content active">
            {% for page in pages_with_broken_links %}
            <div class="page-card" data-page-url="{{ page.page_url }}">
                <div class="page-card-header" onclick="toggleCard(this)">
                    <div>
                        <span class="page-url"><a href="{{ page.page_url }}" target="_blank">{{ page.page_url }}</a></span>
                    </div>
                    <span class="badge badge-danger">{{ page.broken_links | length }} broken</span>
                </div>
                <div class="page-card-body">
                    <div class="page-stats">
                        <span class="page-stat">Total links: <strong>{{ page.total_links }}</strong></span>
                        <span class="page-stat">Duration: <strong>{{ "%.1f" | format(page.check_duration) }}s</strong></span>
                        <span class="page-stat">Page status: <strong>{{ page.page_status_code or 'N/A' }}</strong></span>
                    </div>
                    <table class="link-table">
                        <thead>
                            <tr>
                                <th>#</th>
                                <th>Broken URL</th>
                                <th>Anchor Text</th>
                                <th>Tag</th>
                                <th>Status</th>
                                <th>Error</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for link in page.broken_links %}
                            <tr data-status="{{ link.status_code }}">
                                <td>{{ loop.index }}</td>
                                <td class="link-url"><a href="{{ link.url }}" target="_blank">{{ link.url }}</a></td>
                                <td>{{ link.anchor_text }}</td>
                                <td><code>&lt;{{ link.element_tag }}&gt;</code></td>
                                <td>
                                    {% if link.status_code == 404 %}
                                    <span class="status-code status-404">{{ link.status_code }}</span>
                                    {% elif link.status_code == 403 %}
                                    <span class="status-code status-403">{{ link.status_code }}</span>
                                    {% elif link.status_code >= 500 %}
                                    <span class="status-code status-500">{{ link.status_code }}</span>
                                    {% elif link.status_code == 0 %}
                                    <span class="status-code status-0">ERR</span>
                                    {% else %}
                                    <span class="status-code status-other">{{ link.status_code }}</span>
                                    {% endif %}
                                </td>
                                <td style="font-size:0.8rem;">{{ link.error_message or '—' }}</td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>

                    {% if page.screenshot_path %}
                    <div class="screenshot-section">
                        <h4>&#128247; Entry Point Screenshot (broken links highlighted in red)</h4>
                        <div class="screenshot-container">
                            <img src="{{ page.screenshot_path }}"
                                 alt="Screenshot of {{ page.page_url }}"
                                 onclick="openModal(this.src)"
                                 style="cursor: zoom-in;">
                        </div>
                    </div>
                    {% endif %}
                </div>
            </div>
            {% endfor %}

            {% if not pages_with_broken_links %}
            <div style="text-align:center; padding:60px 20px; color: var(--success);">
                <div style="font-size:3rem; margin-bottom:16px;">&#9989;</div>
                <h2>No Broken Links Found!</h2>
                <p style="color: var(--text-muted); margin-top:8px;">All {{ total_links }} links across {{ total_pages }} pages are healthy.</p>
            </div>
            {% endif %}
        </div>

        <!-- ALL PAGES TAB -->
        <div id="tab-all" class="tab-content">
            {% for page in all_pages %}
            <div class="page-card" data-page-url="{{ page.page_url }}">
                <div class="page-card-header" onclick="toggleCard(this)">
                    <div>
                        <span class="page-url"><a href="{{ page.page_url }}" target="_blank">{{ page.page_url }}</a></span>
                    </div>
                    <div>
                        {% if page.broken_links %}
                        <span class="badge badge-danger">{{ page.broken_links | length }} broken</span>
                        {% else %}
                        <span class="badge badge-success">&#10003; All OK</span>
                        {% endif %}
                        <span class="badge" style="background:rgba(59,130,246,0.15);color:var(--accent-light);">{{ page.total_links }} links</span>
                    </div>
                </div>
                <div class="page-card-body">
                    <div class="page-stats">
                        <span class="page-stat">Total links: <strong>{{ page.total_links }}</strong></span>
                        <span class="page-stat">Broken: <strong>{{ page.broken_links | length }}</strong></span>
                        <span class="page-stat">Duration: <strong>{{ "%.1f" | format(page.check_duration) }}s</strong></span>
                        <span class="page-stat">Page HTTP: <strong>{{ page.page_status_code or 'N/A' }}</strong></span>
                    </div>
                </div>
            </div>
            {% endfor %}
        </div>

        <!-- SCREENSHOTS TAB -->
        <div id="tab-screenshots" class="tab-content">
            {% for ss in screenshots %}
            <div class="page-card">
                <div class="page-card-header" onclick="toggleCard(this)">
                    <span class="page-url"><a href="{{ ss.page_url }}" target="_blank">{{ ss.page_url }}</a></span>
                    {% if ss.success %}
                    <span class="badge badge-success">Captured</span>
                    {% else %}
                    <span class="badge badge-danger">Failed</span>
                    {% endif %}
                </div>
                <div class="page-card-body">
                    {% if ss.success and ss.screenshot_path %}
                    <div class="screenshot-section">
                        <h4>&#128247; Page Screenshot with Highlighted Broken Links</h4>
                        <div class="screenshot-container">
                            <img src="{{ ss.screenshot_path }}"
                                 alt="Screenshot of {{ ss.page_url }}"
                                 onclick="openModal(this.src)"
                                 style="cursor: zoom-in;">
                        </div>
                    </div>
                    {% elif ss.error_message %}
                    <div style="padding:24px; color: var(--danger-light);">
                        Error: {{ ss.error_message }}
                    </div>
                    {% endif %}
                </div>
            </div>
            {% endfor %}

            {% if not screenshots %}
            <div style="text-align:center; padding:60px 20px; color: var(--text-muted);">
                <div style="font-size:3rem; margin-bottom:16px;">&#128247;</div>
                <p>No screenshots captured. Screenshots are taken only for pages with broken links.</p>
            </div>
            {% endif %}
        </div>
    </div>

    <!-- Lightbox Modal -->
    <div class="modal-overlay" id="imageModal" onclick="closeModal()">
        <img src="" alt="Full screenshot" id="modalImage">
    </div>

    <!-- Scroll to top -->
    <button class="scroll-top" id="scrollTopBtn" onclick="window.scrollTo({top:0,behavior:'smooth'})">&#8593;</button>

    <script>
        // Tab switching
        function switchTab(tab) {
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            event.target.classList.add('active');
            document.getElementById('tab-' + tab).classList.add('active');
        }

        // Toggle page cards
        function toggleCard(header) {
            header.parentElement.classList.toggle('open');
        }

        // Filter
        function filterCards() {
            const search = document.getElementById('searchInput').value.toLowerCase();
            const status = document.getElementById('statusFilter').value;
            document.querySelectorAll('.page-card').forEach(card => {
                const text = card.textContent.toLowerCase();
                const matchSearch = !search || text.includes(search);
                let matchStatus = true;
                if (status) {
                    const rows = card.querySelectorAll('tr[data-status]');
                    if (rows.length > 0) {
                        matchStatus = Array.from(rows).some(r => r.dataset.status === status);
                    }
                }
                card.style.display = (matchSearch && matchStatus) ? '' : 'none';
            });
        }

        // Modal
        function openModal(src) {
            document.getElementById('modalImage').src = src;
            document.getElementById('imageModal').classList.add('active');
        }
        function closeModal() {
            document.getElementById('imageModal').classList.remove('active');
        }
        document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

        // Scroll-to-top button
        window.addEventListener('scroll', () => {
            document.getElementById('scrollTopBtn').style.display = window.scrollY > 400 ? 'block' : 'none';
        });

        // Auto-expand first card with broken links
        const firstBroken = document.querySelector('#tab-broken .page-card');
        if (firstBroken) firstBroken.classList.add('open');
    </script>
</body>
</html>
""")


class ReportGenerator:
    """Generates HTML reports for broken link check results."""

    def __init__(self, output_dir: str = "reports"):
        self.output_dir = os.path.abspath(output_dir)
        os.makedirs(self.output_dir, exist_ok=True)

    def generate(
        self,
        page_results: list,
        screenshot_results: list,
        source_file: str,
        report_filename: str = None,
    ) -> str:
        """
        Generate an HTML report.

        Args:
            page_results: List of PageResult objects.
            screenshot_results: List of ScreenshotResult objects.
            source_file: Name of the input source (sitemap/CSV).
            report_filename: Custom report filename.

        Returns:
            Path to the generated HTML report.
        """
        if report_filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            report_filename = f"broken_links_report_{timestamp}.html"

        report_path = os.path.join(self.output_dir, report_filename)

        # Build screenshot lookup: page_url -> relative screenshot path
        screenshot_map = {}
        for ss in screenshot_results:
            if ss.success and ss.screenshot_path and os.path.exists(ss.screenshot_path):
                # Embed screenshot as base64 for portability
                encoded = self._encode_image_base64(ss.screenshot_path)
                screenshot_map[ss.page_url] = encoded

        # Prepare data for template
        pages_with_broken_links = []
        all_pages_data = []
        total_links = 0
        total_broken = 0
        total_duration = 0

        for pr in page_results:
            total_links += pr.total_links
            total_broken += len(pr.broken_links)
            total_duration += pr.check_duration

            page_data = {
                "page_url": pr.page_url,
                "total_links": pr.total_links,
                "broken_links": [self._link_to_dict(l) for l in pr.broken_links],
                "check_duration": pr.check_duration,
                "page_status_code": pr.page_status_code,
                "page_error": pr.page_error,
                "screenshot_path": screenshot_map.get(pr.page_url, ""),
            }

            all_pages_data.append(page_data)
            if pr.broken_links:
                pages_with_broken_links.append(page_data)

        # Format duration
        minutes = int(total_duration // 60)
        seconds = int(total_duration % 60)
        duration_str = f"{minutes}m {seconds}s" if minutes > 0 else f"{seconds}s"

        # Render template
        html = HTML_TEMPLATE.render(
            report_date=datetime.now().strftime("%B %d, %Y at %I:%M %p"),
            source_file=source_file,
            total_pages=len(page_results),
            total_links=total_links,
            total_broken=total_broken,
            pages_with_issues=len(pages_with_broken_links),
            total_duration=duration_str,
            pages_with_broken_links=pages_with_broken_links,
            all_pages=all_pages_data,
            screenshots=[self._screenshot_to_dict(ss, screenshot_map) for ss in screenshot_results],
            screenshot_count=len([s for s in screenshot_results if s.success]),
        )

        with open(report_path, "w", encoding="utf-8") as f:
            f.write(html)

        logger.info(f"Report generated: {report_path}")
        return report_path

    @staticmethod
    def _link_to_dict(link) -> dict:
        return {
            "url": link.url,
            "anchor_text": link.anchor_text,
            "element_tag": link.element_tag,
            "attribute": link.attribute,
            "status_code": link.status_code or 0,
            "error_message": link.error_message,
        }

    @staticmethod
    def _screenshot_to_dict(ss, screenshot_map: dict) -> dict:
        return {
            "page_url": ss.page_url,
            "screenshot_path": screenshot_map.get(ss.page_url, ""),
            "success": ss.success,
            "error_message": ss.error_message,
        }

    @staticmethod
    def _encode_image_base64(filepath: str) -> str:
        """Encode an image to a base64 data URI."""
        try:
            with open(filepath, "rb") as f:
                data = f.read()
            encoded = base64.b64encode(data).decode("utf-8")
            return f"data:image/png;base64,{encoded}"
        except Exception as e:
            logger.error(f"Could not encode image {filepath}: {e}")
            return ""
