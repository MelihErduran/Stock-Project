from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import httpx
from pydantic import BaseModel, Field

FINNHUB_BASE_URL = "https://finnhub.io/api/v1"
MAX_ARTICLES = 10
FRESH_HOURS = 72

CATALYST_KEYWORDS = re.compile(
    r"\b(earnings|fda|lawsuit|merger|acquisition|guidance|sec\b|"
    r"regulatory|ceo|resign|analyst|rating|product launch)\b",
    re.IGNORECASE,
)


class NewsArticle(BaseModel):
    headline: str
    summary: str
    url: str
    source: str
    published_at: str


def _parse_article(item: dict) -> NewsArticle | None:
    headline = (item.get("headline") or "").strip()
    if not headline:
        return None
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
    if published >= fresh_cutoff:
        return True
    text = f"{article.headline} {article.summary}"
    return bool(CATALYST_KEYWORDS.search(text))


def fetch_company_news(
    symbol: str,
    api_key: str,
    *,
    days_back: int = 7,
) -> list[NewsArticle]:
    if not api_key.strip():
        return []

    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=days_back)).date().isoformat()
    end = now.date().isoformat()

    try:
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
    except (httpx.HTTPError, ValueError):
        return []

    if not isinstance(payload, list):
        return []

    fresh_cutoff = now - timedelta(hours=FRESH_HOURS)
    articles: list[NewsArticle] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        article = _parse_article(item)
        if article is None:
            continue
        if _is_fresh(article, now=now, fresh_cutoff=fresh_cutoff):
            articles.append(article)

    return articles[:MAX_ARTICLES]
