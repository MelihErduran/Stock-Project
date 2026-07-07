from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from agents.news_fetcher import NewsArticle, fetch_company_news, _is_fresh


def test_is_fresh_within_72_hours():
    now = datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc)
    article = NewsArticle(
        headline="NVDA rises",
        summary="Stock up",
        url="https://example.com/1",
        source="Reuters",
        published_at=(now - timedelta(hours=24)).isoformat(),
    )
    fresh_cutoff = now - timedelta(hours=72)
    assert _is_fresh(article, now=now, fresh_cutoff=fresh_cutoff) is True


def test_is_fresh_old_with_catalyst_keyword():
    now = datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc)
    article = NewsArticle(
        headline="NVDA earnings preview",
        summary="Ahead of report",
        url="https://example.com/2",
        source="Bloomberg",
        published_at=(now - timedelta(days=5)).isoformat(),
    )
    fresh_cutoff = now - timedelta(hours=72)
    assert _is_fresh(article, now=now, fresh_cutoff=fresh_cutoff) is True


def test_fetch_company_news_empty_without_key():
    assert fetch_company_news("NVDA", "") == []


def test_fetch_company_news_parses_response():
    now_ts = int(datetime(2026, 7, 7, 12, 0, tzinfo=timezone.utc).timestamp())
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = [
        {
            "headline": "Apple unveils product",
            "summary": "Launch event",
            "url": "https://example.com/aapl",
            "source": "CNBC",
            "datetime": now_ts,
        }
    ]

    with patch("agents.news_fetcher.httpx.get", return_value=mock_response):
        articles = fetch_company_news("AAPL", "test-key", days_back=7)

    assert len(articles) == 1
    assert articles[0].headline == "Apple unveils product"
    assert articles[0].url == "https://example.com/aapl"
