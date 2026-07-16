from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.sector_metadata import MACRO_TAGS, SectorMetadata

logger = logging.getLogger(__name__)

FINNHUB_BASE_URL = "https://finnhub.io/api/v1"
UNKNOWN_SECTOR = "Unknown"
DEFAULT_MACRO_TAG = "other"

SECTOR_TO_MACRO: dict[str, str] = {
    "Technology": "fed_sensitive",
    "Real Estate": "fed_sensitive",
    "Communication Services": "fed_sensitive",
    "Consumer Staples": "defensive",
    "Utilities": "defensive",
    "Health Care": "defensive",
    "Consumer Discretionary": "cyclical",
    "Industrials": "cyclical",
    "Financials": "cyclical",
    "Energy": "commodity",
    "Materials": "commodity",
}


@dataclass(frozen=True)
class SectorInfo:
    symbol: str
    company_name: str | None
    sector: str
    industry: str | None
    macro_tag: str
    source: str


def _seed_path() -> Path:
    return Path(__file__).resolve().parents[1] / "data" / "sectors_seed.json"


@lru_cache(maxsize=1)
def load_sector_seed() -> dict[str, dict[str, str | None]]:
    path = _seed_path()
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, dict[str, str | None]] = {}
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, dict):
            continue
        symbol = str(item.get("symbol") or "").strip().upper()
        if not symbol:
            continue
        macro = str(item.get("macro_tag") or DEFAULT_MACRO_TAG).strip().lower()
        if macro not in MACRO_TAGS:
            macro = DEFAULT_MACRO_TAG
        out[symbol] = {
            "company_name": (str(item["company_name"]).strip() if item.get("company_name") else None),
            "sector": str(item.get("sector") or UNKNOWN_SECTOR).strip() or UNKNOWN_SECTOR,
            "industry": (str(item["industry"]).strip() if item.get("industry") else None),
            "macro_tag": macro,
        }
    return out


def _normalize_macro(tag: str | None, *, sector: str) -> str:
    if tag and tag.strip().lower() in MACRO_TAGS:
        return tag.strip().lower()
    return SECTOR_TO_MACRO.get(sector, DEFAULT_MACRO_TAG)


def _fetch_finnhub_profile(symbol: str, api_key: str) -> SectorInfo | None:
    try:
        response = httpx.get(
            f"{FINNHUB_BASE_URL}/stock/profile2",
            params={"symbol": symbol.upper(), "token": api_key},
            timeout=15.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        return None
    if not isinstance(payload, dict) or not payload:
        return None

    sector = (
        str(payload.get("gicsSector") or "").strip()
        or str(payload.get("finnhubIndustry") or "").strip()
        or UNKNOWN_SECTOR
    )
    industry = str(payload.get("finnhubIndustry") or "").strip() or None
    company_name = str(payload.get("name") or "").strip() or None
    seed = load_sector_seed().get(symbol.upper())
    macro = _normalize_macro(
        seed.get("macro_tag") if seed else None,
        sector=sector,
    )
    if sector == UNKNOWN_SECTOR:
        return None
    return SectorInfo(
        symbol=symbol.upper(),
        company_name=company_name,
        sector=sector,
        industry=industry,
        macro_tag=macro,
        source="finnhub",
    )


def _from_seed(symbol: str) -> SectorInfo | None:
    item = load_sector_seed().get(symbol.upper())
    if item is None:
        return None
    return SectorInfo(
        symbol=symbol.upper(),
        company_name=item.get("company_name"),
        sector=str(item.get("sector") or UNKNOWN_SECTOR),
        industry=item.get("industry"),
        macro_tag=str(item.get("macro_tag") or DEFAULT_MACRO_TAG),
        source="seed",
    )


def _upsert(db: Session, info: SectorInfo) -> SectorMetadata:
    row = db.get(SectorMetadata, info.symbol)
    if row is None:
        row = SectorMetadata(symbol=info.symbol)
        db.add(row)
    row.company_name = info.company_name
    row.sector = info.sector
    row.industry = info.industry
    row.macro_tag = info.macro_tag
    row.source = info.source
    db.flush()
    return row


def _row_to_info(row: SectorMetadata) -> SectorInfo:
    return SectorInfo(
        symbol=row.symbol,
        company_name=row.company_name,
        sector=row.sector or UNKNOWN_SECTOR,
        industry=row.industry,
        macro_tag=row.macro_tag if row.macro_tag in MACRO_TAGS else DEFAULT_MACRO_TAG,
        source=row.source,
    )


def resolve_sector_metadata(
    db: Session,
    symbol: str,
    *,
    finnhub_api_key: str | None = None,
    force_refresh: bool = False,
) -> SectorInfo:
    """Resolve sector metadata: DB cache → Finnhub profile2 → seed → Unknown."""
    sym = symbol.strip().upper()
    if not force_refresh:
        existing = db.get(SectorMetadata, sym)
        if existing is not None and existing.sector and existing.sector != UNKNOWN_SECTOR:
            return _row_to_info(existing)

    api_key = (finnhub_api_key if finnhub_api_key is not None else settings.finnhub_api_key).strip()
    if api_key:
        finnhub = _fetch_finnhub_profile(sym, api_key)
        if finnhub is not None:
            row = _upsert(db, finnhub)
            return _row_to_info(row)

    seed = _from_seed(sym)
    if seed is not None:
        row = _upsert(db, seed)
        return _row_to_info(row)

    unknown = SectorInfo(
        symbol=sym,
        company_name=None,
        sector=UNKNOWN_SECTOR,
        industry=None,
        macro_tag=DEFAULT_MACRO_TAG,
        source="seed",
    )
    _upsert(db, unknown)
    return unknown


def get_sector_info(db: Session, symbol: str) -> SectorInfo:
    """Lookup-only helper for API: resolve without forcing Finnhub if DB/seed hit."""
    return resolve_sector_metadata(db, symbol)
