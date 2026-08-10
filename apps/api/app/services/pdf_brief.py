"""Render the morning digest email HTML directly to PDF via headless Chrome/Chromium."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from app.services.morning_digest import DigestContent

logger = logging.getLogger(__name__)

_CHROME_CANDIDATES = (
    os.environ.get("CHROME_PATH"),
    os.environ.get("CHROMIUM_PATH"),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/lib/chromium/chromium",
)

# Injected so print layout matches the email card (no browser chrome margins).
_PRINT_CSS = """
<style>
  @page { size: Letter; margin: 0; }
  html, body { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
</style>
"""


class PdfRenderError(RuntimeError):
    """Raised when the email HTML cannot be printed to PDF."""


def find_chrome() -> str | None:
    for path in _CHROME_CANDIDATES:
        if path and Path(path).is_file() and os.access(path, os.X_OK):
            return path
    for name in ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None


def html_to_pdf(html: str) -> bytes:
    """Print an HTML document to PDF using headless Chrome/Chromium."""
    chrome = find_chrome()
    if chrome is None:
        raise PdfRenderError(
            "PDF export requires Chrome or Chromium. "
            "Install Chromium or set CHROME_PATH."
        )

    # Ensure print CSS is present once.
    if "@page" not in html:
        if "</head>" in html:
            html = html.replace("</head>", _PRINT_CSS + "</head>", 1)
        else:
            html = _PRINT_CSS + html

    with tempfile.TemporaryDirectory(prefix="signalos-brief-") as tmp:
        html_path = Path(tmp) / "brief.html"
        pdf_path = Path(tmp) / "brief.pdf"
        html_path.write_text(html, encoding="utf-8")

        cmd = [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--disable-dev-shm-usage",
            "--no-sandbox",
            f"--print-to-pdf={pdf_path}",
            html_path.resolve().as_uri(),
        ]
        try:
            completed = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                timeout=60,
            )
        except subprocess.TimeoutExpired as exc:
            raise PdfRenderError("Timed out rendering brief PDF.") from exc

        if completed.returncode != 0 or not pdf_path.is_file():
            stderr = (completed.stderr or b"").decode("utf-8", errors="replace")[-500:]
            logger.error("Chrome PDF render failed: %s", stderr)
            raise PdfRenderError(
                f"Chrome failed to render brief PDF (exit {completed.returncode})."
            )

        data = pdf_path.read_bytes()
        if not data.startswith(b"%PDF"):
            raise PdfRenderError("Chrome produced an invalid PDF.")
        return data


def digest_content_to_pdf(content: DigestContent) -> bytes:
    """Export the digest as a PDF that mirrors the email HTML."""
    html = (content.html_body or "").strip()
    if not html:
        raise PdfRenderError("Digest has no HTML body to export.")
    return html_to_pdf(html)
