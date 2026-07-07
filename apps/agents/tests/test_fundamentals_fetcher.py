from datetime import date, datetime, timezone
from unittest.mock import patch

from agents.fundamentals_fetcher import fetch_fundamentals


def test_seed_fundamentals_for_nvda():
    reference = datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc)
    snapshot = fetch_fundamentals("NVDA", reference, finnhub_api_key="")
    assert snapshot is not None
    assert snapshot.symbol == "NVDA"
    assert snapshot.source == "seed"
    assert snapshot.revenue_growth_pct == 78.0
    assert snapshot.earnings_date == date(2026, 8, 27)


def test_unknown_symbol_returns_none_without_seed():
    reference = datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc)
    snapshot = fetch_fundamentals("ZZZZ", reference, finnhub_api_key="")
    assert snapshot is None


def test_finnhub_metrics_used_when_available():
    reference = datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc)
    metric_payload = {
        "metric": {
            "revenueGrowthTTMYoy": 25.0,
            "epsGrowthTTMYoy": 18.0,
            "grossMarginTTM": 50.0,
            "operatingMarginTTM": 22.0,
            "peNormalizedAnnual": 30.0,
        }
    }
    earnings_payload = {
        "earningsCalendar": [{"date": "2026-09-15", "symbol": "NVDA"}]
    }

    with patch("agents.fundamentals_fetcher.httpx.get") as mock_get:
        mock_get.return_value.raise_for_status.return_value = None
        mock_get.return_value.json.side_effect = [metric_payload, earnings_payload]
        snapshot = fetch_fundamentals("NVDA", reference, finnhub_api_key="test-key")

    assert snapshot is not None
    assert snapshot.source == "finnhub"
    assert snapshot.revenue_growth_pct == 25.0
    assert snapshot.earnings_date == date(2026, 9, 15)
