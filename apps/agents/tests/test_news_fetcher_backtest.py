from datetime import datetime, timezone

from agents.news_fetcher import (
    NewsArticle,
    _filter_articles,
    _load_seed_articles,
    _within_reference_time,
    fetch_company_news,
    fetch_company_news_with_meta,
)


def test_fetch_company_news_uses_seed_for_historical_backtest():
    ref = datetime(2024, 1, 5, 12, 0, tzinfo=timezone.utc)
    articles, source = fetch_company_news_with_meta(
        "NVDA",
        "unused-key",
        days_back=7,
        reference_time=ref,
    )
    assert source == "seed"
    assert len(articles) >= 1
    assert all("NVDA" in a.headline or "Nvidia" in a.headline for a in articles)


def test_point_in_time_excludes_future_articles():
    ref = datetime(2024, 1, 3, 12, 0, tzinfo=timezone.utc)
    raw = [
        {
            "headline": "Before bar",
            "summary": "ok",
            "url": "https://example.com/1",
            "source": "Reuters",
            "published_at": "2024-01-02T10:00:00+00:00",
        },
        {
            "headline": "After bar",
            "summary": "future",
            "url": "https://example.com/2",
            "source": "Reuters",
            "published_at": "2024-01-04T10:00:00+00:00",
        },
    ]
    articles = _filter_articles(raw, reference_time=ref, days_back=7)
    headlines = [a.headline for a in articles]
    assert "Before bar" in headlines
    assert "After bar" not in headlines


def test_within_reference_time():
    ref = datetime(2024, 1, 3, 12, 0, tzinfo=timezone.utc)
    before = NewsArticle(
        headline="Before",
        summary="",
        url="",
        source="Reuters",
        published_at="2024-01-03T11:00:00+00:00",
    )
    after = NewsArticle(
        headline="After",
        summary="",
        url="",
        source="Reuters",
        published_at="2024-01-03T13:00:00+00:00",
    )
    assert _within_reference_time(before, ref) is True
    assert _within_reference_time(after, ref) is False


def test_seed_loader_filters_symbol_and_window():
    ref = datetime(2024, 1, 8, 12, 0, tzinfo=timezone.utc)
    rows = _load_seed_articles(symbol="NVDA", reference_time=ref, days_back=7)
    assert rows
    assert all(item["symbol"] == "NVDA" for item in rows)


def test_fetch_company_news_empty_without_key_uses_seed():
    ref = datetime(2024, 5, 3, 12, 0, tzinfo=timezone.utc)
    articles = fetch_company_news("NVDA", "", days_back=14, reference_time=ref)
    assert len(articles) >= 1
