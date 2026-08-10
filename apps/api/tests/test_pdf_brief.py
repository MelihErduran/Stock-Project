"""PDF brief = email HTML printed via headless Chrome."""

from datetime import date
from uuid import uuid4

import pytest

from app.services.morning_digest import DigestContent
from app.services.pdf_brief import digest_content_to_pdf, find_chrome

SAMPLE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Your portfolio brief</title>
</head>
<body style="margin:0;padding:0;background:#f4f4f5;font-family:sans-serif;color:#18181b;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f4f4f5;padding:24px 12px;">
    <tr>
      <td align="center">
        <table role="presentation" width="560" cellspacing="0" cellpadding="0" style="max-width:560px;background:#ffffff;border:1px solid #e4e4e7;border-radius:12px;">
          <tr>
            <td style="padding:20px 24px;border-bottom:1px solid #f4f4f5;">
              <div style="font-size:11px;letter-spacing:0.16em;text-transform:uppercase;color:#71717a;">SignalOS</div>
              <div style="margin-top:4px;font-size:20px;font-weight:600;">Demo Portfolio</div>
              <div style="margin-top:4px;font-size:13px;color:#71717a;">Aug 10 brief</div>
            </td>
          </tr>
          <tr>
            <td style="padding:20px 24px;">
              <div style="font-size:12px;color:#71717a;text-transform:uppercase;letter-spacing:0.08em;">At a glance</div>
              <div style="margin-top:8px;font-size:28px;font-weight:600;">$49,707.45</div>
              <div style="margin-top:4px;font-size:14px;color:#dc2626;">$-750.70 (-1.49%) today</div>
            </td>
          </tr>
          <tr>
            <td style="padding:0 24px 24px;">
              <a href="http://localhost:3000/v3/dashboard" style="display:inline-block;padding:10px 16px;background:#18181b;color:#ffffff;text-decoration:none;border-radius:8px;font-size:14px;font-weight:600;">Open full report</a>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


@pytest.mark.skipif(find_chrome() is None, reason="Chrome/Chromium not installed")
def test_digest_content_to_pdf_from_email_html():
    content = DigestContent(
        subject="Your portfolio brief — Aug 10, Demo Portfolio",
        text_body="plain text fallback",
        html_body=SAMPLE_HTML,
        portfolio_id=uuid4(),
        snapshot_id=uuid4(),
        local_date=date(2026, 8, 10),
        idempotency_key="test-key",
    )
    pdf = digest_content_to_pdf(content)
    assert pdf.startswith(b"%PDF")
    assert b"%%EOF" in pdf
    # Email content should appear in the printed PDF text stream / fonts embedding
    assert len(pdf) > 5_000
