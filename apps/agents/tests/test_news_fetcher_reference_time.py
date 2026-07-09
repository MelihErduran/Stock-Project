from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from agents.news_fetcher import fetch_company_news


def test_fetch_company_news_uses_reference_time_window():
    ref = datetime(2024, 6, 15, 12, 0, tzinfo=timezone.utc)
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = []

    with patch("agents.news_fetcher.httpx.get", return_value=mock_response) as mock_get:
        fetch_company_news("NVDA", "test-key", days_back=7, reference_time=ref)

    params = mock_get.call_args.kwargs["params"]
    assert params["from"] == "2024-06-08"
    assert params["to"] == "2024-06-15"
