from datetime import date, datetime, timezone

from agents.fallback import fallback_macro_agent
from agents.macro_calendar import MacroEvent


def test_no_events_neutral():
    output = fallback_macro_agent(
        "NVDA",
        [],
        datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc),
    )
    assert output.regime_label == "neutral"
    assert output.score == 0
    assert output.risk_flags == []


def test_fomc_within_24h_event_risk_high():
    events = [
        MacroEvent(
            name="FOMC Rate Decision",
            event_type="fomc",
            event_date=date(2026, 7, 7),
            impact="high",
        )
    ]
    output = fallback_macro_agent(
        "NVDA",
        events,
        datetime(2026, 7, 6, 20, 0, tzinfo=timezone.utc),
    )
    assert output.regime_label == "event_risk_high"
    assert output.score == -60
    assert any("FOMC" in flag for flag in output.risk_flags)
    assert output.needs_human_review is True


def test_cpi_within_48h_risk_off():
    events = [
        MacroEvent(
            name="US CPI Release",
            event_type="cpi",
            event_date=date(2026, 7, 8),
            impact="high",
        )
    ]
    output = fallback_macro_agent(
        "NVDA",
        events,
        datetime(2026, 7, 6, 12, 0, tzinfo=timezone.utc),
    )
    assert output.regime_label == "risk_off"
    assert output.score < 0
    assert any("CPI" in flag for flag in output.risk_flags)
