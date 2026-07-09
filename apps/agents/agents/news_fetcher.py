from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, Field

FINNHUB_BASE_URL = "https://finnhub.io/api/v1"
MAX_ARTICLES = 10
FRESH_HOURS = 72
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
NEWS_SEED_FILE = DATA_DIR / "news_seed.json"

CATALYST_KEYWORDS = re.compile(
    r"\b(earnings|fda|lawsuit|merger|acquisition|guidance|sec\b|"
    r"regulatory|ceo|resign|analyst|rating|product launch)\b",
    re.IGNORECASE,
)

NewsSource = Literal["finnhub", "cache", "seed"]


class NewsArticle(BaseModel):
    headline: str
    summary: str
    url: str
    source: str
    published_at: str


def default_news_cache_dir(root: Path | None = None) -> Path:
    base = root or Path.cwd()
    path = base / ".signal" / "news_cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _normalize_reference_time(reference_time: datetime | None) -> datetime:
    now = reference_time or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now


def _parse_article(item: dict) -> NewsArticle | None:
    headline = (item.get("headline") or "").strip()
    if not headline:
        return None

    published_raw = item.get("published_at")
    if published_raw:
        published = datetime.fromisoformat(str(published_raw))
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
    else:
        ts = item.get("datetime")
        if ts is None:
            return None
        published = datetime.fromtimestamp(int(ts), tz=timezone.utc)

    return NewsArticle(
        headline=headline,
        summary=(item.get("summary") or "").strip(),
        url=(item.get("url") or "").strip(),
        source=(item.get("source") or "Finnhub").strip(),
        published_at=published.isoformat(),
    )


def _is_fresh(article: NewsArticle, *, now: datetime, fresh_cutoff: datetime) -> bool:
    published = datetime.fromisoformat(article.published_at)
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    if published >= fresh_cutoff:
        return True
    text = f"{article.headline} {article.summary}"
    return bool(CATALYST_KEYWORDS.search(text))


def _within_reference_time(article: NewsArticle, reference_time: datetime) -> bool:
    published = datetime.fromisoformat(article.published_at)
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    return published <= reference_time


def _filter_articles(
    raw_items: list[dict],
    *,
    reference_time: datetime,
    days_back: int,
) -> list[NewsArticle]:
    window_start = reference_time - timedelta(days=days_back)
    fresh_cutoff = reference_time - timedelta(hours=FRESH_HOURS)
    articles: list[NewsArticle] = []

    for item in raw_items:
        if not isinstance(item, dict):
            continue
        article = _parse_article(item)
        if article is None:
            continue
        published = datetime.fromisoformat(article.published_at)
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if published < window_start or not _within_reference_time(article, reference_time):
            continue
        if _is_fresh(article, now=reference_time, fresh_cutoff=fresh_cutoff):
            articles.append(article)

    return articles[:MAX_ARTICLES]


def _cache_path(
    *,
    symbol: str,
    start: str,
    end: str,
    root: Path | None = None,
) -> Path:
    return default_news_cache_dir(root) / symbol.upper() / f"{start}_{end}.json"


def _load_disk_cache(
    *,
    symbol: str,
    start: str,
    end: str,
    root: Path | None = None,
) -> list[dict]:
    path = _cache_path(symbol=symbol, start=start, end=end, root=root)
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, list) else []


def _save_disk_cache(
    *,
    symbol: str,
    start: str,
    end: str,
    payload: list[dict],
    root: Path | None = None,
) -> None:
    path = _cache_path(symbol=symbol, start=start, end=end, root=root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _load_seed_rows() -> list[dict]:
    if not NEWS_SEED_FILE.exists():
        return []
    payload = json.loads(NEWS_SEED_FILE.read_text(encoding="utf-8"))
    return payload if isinstance(payload, list) else []


def _load_seed_articles(
    *,
    symbol: str,
    reference_time: datetime,
    days_back: int,
) -> list[dict]:
    start = reference_time - timedelta(days=days_back)
    rows: list[dict] = []
    for item in _load_seed_rows():
        if not isinstance(item, dict):
            continue
        if str(item.get("symbol", "")).upper() != symbol.upper():
            continue
        article = _parse_article(item)
        if article is None:
            continue
        published = datetime.fromisoformat(article.published_at)
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if published < start or published > reference_time:
            continue
        rows.append(item)
    return rows


def _fetch_finnhub_raw(
    *,
    symbol: str,
    api_key: str,
    start: str,
    end: str,
) -> list[dict]:
    response = httpx.get(
        f"{FINNHUB_BASE_URL}/company-news",
        params={
            "symbol": symbol.upper(),
            "from": start,
            "to": end,
            "token": api_key,
        },
        timeout=15.0,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        return []
    return [item for item in payload if isinstance(item, dict)]


def fetch_company_news(
    symbol: str,
    api_key: str,
    *,
    days_back: int = 7,
    reference_time: datetime | None = None,
    cache_root: Path | None = None,
) -> list[NewsArticle]:
    articles, _source = fetch_company_news_with_meta(
        symbol,
        api_key,
        days_back=days_back,
        reference_time=reference_time,
        cache_root=cache_root,
    )
    return articles


def fetch_company_news_with_meta(
    symbol: str,
    api_key: str,
    *,
    days_back: int = 7,
    reference_time: datetime | None = None,
    cache_root: Path | None = None,
) -> tuple[list[NewsArticle], NewsSource | None]:
    reference = _normalize_reference_time(reference_time)
    start = (reference - timedelta(days=days_back)).date().isoformat()
    end = reference.date().isoformat()

    raw_items: list[dict] = []
    source: NewsSource | None = None

    if api_key.strip():
        try:
            raw_items = _fetch_finnhub_raw(
                symbol=symbol,
                api_key=api_key,
                start=start,
                end=end,
            )
            if raw_items:
                source = "finnhub"
                _save_disk_cache(
                    symbol=symbol,
                    start=start,
                    end=end,
                    payload=raw_items,
                    root=cache_root,
                )
        except (httpx.HTTPError, ValueError):
            raw_items = []

    if not raw_items:
        raw_items = _load_disk_cache(
            symbol=symbol,
            start=start,
            end=end,
            root=cache_root,
        )
        if raw_items:
            source = "cache"

    if not raw_items:
        raw_items = _load_seed_articles(
            symbol=symbol,
            reference_time=reference,
            days_back=days_back,
        )
        if raw_items:
            source = "seed"

    articles = _filter_articles(
        raw_items,
        reference_time=reference,
        days_back=days_back,
    )
    return articles, source
