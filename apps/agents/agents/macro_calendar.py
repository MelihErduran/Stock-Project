from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel

FINNHUB_BASE_URL = "https://finnhub.io/api/v1"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SEED_FILE = DATA_DIR / "macro_calendar_seed.json"

EventType = Literal["fomc", "cpi", "pce", "jobs", "other"]
ImpactLevel = Literal["high", "medium"]
EventSource = Literal["seed", "finnhub"]


class MacroEvent(BaseModel):
    name: str
    event_type: EventType = "other"
    event_date: date
    impact: ImpactLevel = "medium"
    source: EventSource = "seed"

    def dedupe_key(self) -> str:
        return f"{self.event_date.isoformat()}:{self.name.lower()}"


def _load_seed_events() -> list[MacroEvent]:
    if not SEED_FILE.exists():
        return []
    raw = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    events: list[MacroEvent] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        events.append(
            MacroEvent(
                name=item["name"],
                event_type=item.get("event_type", "other"),
                event_date=date.fromisoformat(item["event_date"]),
                impact=item.get("impact", "medium"),
                source=item.get("source", "seed"),
            )
        )
    return events


def _classify_finnhub_event(name: str) -> EventType:
    lower = name.lower()
    if "fomc" in lower or "fed" in lower and "rate" in lower:
        return "fomc"
    if "cpi" in lower or "consumer price" in lower:
        return "cpi"
    if "pce" in lower or "personal consumption" in lower:
        return "pce"
    if "nonfarm" in lower or "payroll" in lower or "employment" in lower:
        return "jobs"
    return "other"


def _fetch_finnhub_events(
    start: date,
    end: date,
    api_key: str,
) -> list[MacroEvent]:
    try:
        response = httpx.get(
            f"{FINNHUB_BASE_URL}/calendar/economic",
            params={
                "from": start.isoformat(),
                "to": end.isoformat(),
                "token": api_key,
            },
            timeout=15.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        return []

    economic = payload.get("economicCalendar") if isinstance(payload, dict) else payload
    if not isinstance(economic, list):
        return []

    events: list[MacroEvent] = []
    for item in economic:
        if not isinstance(item, dict):
            continue
        country = (item.get("country") or "").upper()
        if country and country not in {"US", "USA"}:
            continue
        impact_raw = (item.get("impact") or "").lower()
        if impact_raw not in {"high", "medium"}:
            continue
        event_date_str = item.get("date") or item.get("time", "")[:10]
        if not event_date_str:
            continue
        try:
            event_date = date.fromisoformat(event_date_str[:10])
        except ValueError:
            continue
        name = (item.get("event") or item.get("title") or "Economic release").strip()
        events.append(
            MacroEvent(
                name=name,
                event_type=_classify_finnhub_event(name),
                event_date=event_date,
                impact="high" if impact_raw == "high" else "medium",
                source="finnhub",
            )
        )
    return events


def _merge_events(events: list[MacroEvent]) -> list[MacroEvent]:
    merged: dict[str, MacroEvent] = {}
    for event in events:
        key = event.dedupe_key()
        if key not in merged:
            merged[key] = event
            continue
        existing = merged[key]
        if existing.source == "seed" and event.source == "finnhub":
            continue
        merged[key] = event
    return sorted(merged.values(), key=lambda e: (e.event_date, e.name))


def get_upcoming_macro_events(
    reference_time: datetime,
    *,
    days_ahead: int = 14,
    finnhub_api_key: str = "",
) -> list[MacroEvent]:
    if reference_time.tzinfo is None:
        reference_time = reference_time.replace(tzinfo=timezone.utc)

    start = reference_time.date()
    end = start + timedelta(days=days_ahead)

    seed_events = [
        event
        for event in _load_seed_events()
        if start <= event.event_date <= end
    ]

    finnhub_events: list[MacroEvent] = []
    if finnhub_api_key.strip():
        finnhub_events = _fetch_finnhub_events(start, end, finnhub_api_key.strip())

    return _merge_events(seed_events + finnhub_events)


def hours_until_event(reference_time: datetime, event: MacroEvent) -> float:
    if reference_time.tzinfo is None:
        reference_time = reference_time.replace(tzinfo=timezone.utc)
    event_dt = datetime.combine(
        event.event_date,
        datetime.min.time(),
        tzinfo=timezone.utc,
    )
    return (event_dt - reference_time).total_seconds() / 3600
