from datetime import date, datetime, timezone
from unittest.mock import patch

from agents.macro_calendar import MacroEvent, get_upcoming_macro_events


def test_seed_events_filtered_by_date_window():
    reference = datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc)
    events = get_upcoming_macro_events(reference, days_ahead=14, finnhub_api_key="")
    names = {event.name for event in events}
    assert "US CPI Release" in names
    assert all(event.event_date <= date(2026, 7, 20) for event in events)
    assert all(event.event_date >= date(2026, 7, 6) for event in events)


def test_fomc_included_with_wider_window():
    reference = datetime(2026, 7, 20, 12, 0, tzinfo=timezone.utc)
    events = get_upcoming_macro_events(reference, days_ahead=14, finnhub_api_key="")
    names = {event.name for event in events}
    assert "FOMC Rate Decision" in names


def test_finnhub_events_merged_and_deduped():
    reference = datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc)
    finnhub_payload = {
        "economicCalendar": [
            {
                "country": "US",
                "event": "US CPI Release",
                "date": "2026-07-15",
                "impact": "high",
            },
            {
                "country": "US",
                "event": "Retail Sales",
                "date": "2026-07-16",
                "impact": "high",
            },
        ]
    }

    with patch("agents.macro_calendar.httpx.get") as mock_get:
        mock_get.return_value.json.return_value = finnhub_payload
        mock_get.return_value.raise_for_status.return_value = None
        events = get_upcoming_macro_events(
            reference,
            days_ahead=14,
            finnhub_api_key="test-key",
        )

    assert len(events) >= 2
    cpi_events = [e for e in events if e.name == "US CPI Release"]
    assert len(cpi_events) == 1
    assert cpi_events[0].source == "seed"


def test_hours_until_event():
    from agents.macro_calendar import hours_until_event

    reference = datetime(2026, 7, 29, 12, 0, tzinfo=timezone.utc)
    event = MacroEvent(
        name="FOMC Rate Decision",
        event_type="fomc",
        event_date=date(2026, 7, 30),
        impact="high",
    )
    hours = hours_until_event(reference, event)
    assert 10 < hours < 14
