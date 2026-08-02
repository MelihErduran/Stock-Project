"""Minimal PDF brief builder."""

from uuid import uuid4
from datetime import date

from app.services.morning_digest import DigestContent
from app.services.pdf_brief import digest_content_to_pdf


def test_digest_content_to_pdf_starts_with_pdf_header():
    content = DigestContent(
        subject="Your portfolio brief — Jul 30, Demo",
        text_body="Total value: $10,000\nDay P/L: +$12\n\nCompliance note.",
        html_body="<p>hi</p>",
        portfolio_id=uuid4(),
        snapshot_id=uuid4(),
        local_date=date(2026, 7, 30),
        idempotency_key="test-key",
    )
    pdf = digest_content_to_pdf(content)
    assert pdf.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf
