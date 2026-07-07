from datetime import datetime

from agents.base import AgentOutput, AgentSource
from agents.fusion_result import FusionResult
from agents.macro_calendar import MacroEvent, hours_until_event
from agents.macro_output import MacroAgentOutput
from agents.news_fetcher import NewsArticle
from agents.news_output import NewsAgentOutput
from agents.technical_input import TechnicalSignalInput

CATALYST_KEYWORDS: dict[str, tuple[str, ...]] = {
    "earnings": ("earnings", "eps", "revenue beat", "revenue miss", "guidance"),
    "product_launch": ("launch", "unveil", "new product"),
    "regulatory": ("fda", "sec", "regulatory", "antitrust"),
    "lawsuit": ("lawsuit", "sued", "litigation"),
    "management_change": ("ceo", "cfo", "resign", "appoint"),
    "analyst_rating": ("upgrade", "downgrade", "price target", "analyst"),
    "macro_sensitive": ("fed", "inflation", "tariff", "recession"),
    "merger_acquisition": ("merger", "acquisition", "acquire", "buyout"),
}


def _normalized_score(input_data: TechnicalSignalInput) -> int:
    if input_data.signal == "bullish":
        return input_data.technical_score
    if input_data.signal == "bearish":
        return -input_data.technical_score
    component_sum = (
        input_data.trend_score + input_data.momentum_score + input_data.volume_score
    )
    return max(-100, min(100, component_sum * 25))


def _confidence(input_data: TechnicalSignalInput) -> float:
    aligned = sum(
        1
        for score in (
            input_data.trend_score,
            input_data.momentum_score,
            input_data.volume_score,
        )
        if score != 0
    )
    base = input_data.technical_score / 100
    volume_boost = 0.1 if float(input_data.relative_volume) >= 1.5 else 0.0
    alignment_boost = 0.05 * aligned
    return round(min(1.0, max(0.0, base + volume_boost + alignment_boost)), 2)


def _positive_factors(input_data: TechnicalSignalInput) -> list[str]:
    factors: list[str] = []
    if input_data.trend_score > 0:
        factors.append("EMA trend positive")
    if input_data.momentum_score > 0:
        factors.append("RSI and MACD momentum positive")
    if input_data.volume_score > 0:
        factors.append(
            f"Relative volume elevated ({input_data.relative_volume}x)"
        )
    return factors


def _negative_factors(input_data: TechnicalSignalInput) -> list[str]:
    factors: list[str] = []
    if input_data.trend_score < 0:
        factors.append("EMA trend negative")
    if input_data.momentum_score < 0:
        factors.append("RSI and MACD momentum negative")
    if input_data.volume_score < 0:
        factors.append("Relative volume weak on down move")
    return factors


def _risk_flags(input_data: TechnicalSignalInput) -> list[str]:
    flags: list[str] = []
    if input_data.signal == "bullish":
        flags.append("Signal depends on price holding above recent support")
    elif input_data.signal == "bearish":
        flags.append("Signal depends on price staying below breakdown level")
    if float(input_data.relative_volume) < 1.0:
        flags.append("Relative volume below average")
    return flags


def fallback_technical_agent(input_data: TechnicalSignalInput) -> AgentOutput:
    return AgentOutput(
        agent_name="technical_agent",
        symbol=input_data.symbol,
        score=_normalized_score(input_data),
        confidence=_confidence(input_data),
        summary=(
            f"Technical layer: {input_data.signal} on {input_data.timeframe} "
            f"with composite score {input_data.technical_score}."
        ),
        positive_factors=_positive_factors(input_data),
        negative_factors=_negative_factors(input_data),
        risk_flags=_risk_flags(input_data),
        sources=[AgentSource(title="TradingView webhook", url=None)],
        needs_human_review=False,
    )


def _signal_label(final_score: int) -> str:
    if final_score >= 70:
        return "strong_bullish"
    if final_score >= 35:
        return "cautious_bullish"
    if final_score <= -70:
        return "strong_bearish"
    if final_score <= -35:
        return "cautious_bearish"
    return "neutral"


def _risk_level(technical: AgentOutput) -> str:
    if technical.score <= -70:
        return "high"
    if not technical.positive_factors:
        return "medium"
    return "low"


def _invalidation(technical: AgentOutput) -> str:
    if technical.score >= 35:
        return (
            "Signal weakens on a close below recent support or fading relative volume."
        )
    if technical.score <= -35:
        return "Signal weakens on a close back above the breakdown level."
    return "Signal remains neutral until trend and momentum align."


def fallback_fusion_v0(technical: AgentOutput) -> FusionResult:
    # Day 5 v0: technical-only fusion; full weighted formula arrives with Days 6–9.
    final_score = max(-100, min(100, technical.score))
    return FusionResult(
        final_score=final_score,
        signal_label=_signal_label(final_score),
        confidence=technical.confidence,
        explanation=technical.summary,
        risk_level=_risk_level(technical),
        invalidation_condition=_invalidation(technical),
        recommended_mode="paper_trade_only",
    )


def _detect_catalyst(articles: list[NewsArticle]) -> str:
    for article in articles:
        text = f"{article.headline} {article.summary}".lower()
        for catalyst, keywords in CATALYST_KEYWORDS.items():
            if any(keyword in text for keyword in keywords):
                return catalyst
    return "none"


def _headline_sentiment(headline: str) -> int:
    lower = headline.lower()
    negative = ("fall", "drop", "miss", "cut", "downgrade", "lawsuit", "probe", "decline")
    positive = ("rise", "surge", "beat", "upgrade", "record", "gain", "soar")
    neg_hits = sum(1 for word in negative if word in lower)
    pos_hits = sum(1 for word in positive if word in lower)
    if pos_hits > neg_hits:
        return min(100, 20 + pos_hits * 15)
    if neg_hits > pos_hits:
        return max(-100, -20 - neg_hits * 15)
    return 0


def fallback_news_agent(symbol: str, articles: list[NewsArticle]) -> NewsAgentOutput:
    if not articles:
        return NewsAgentOutput(
            agent_name="news_agent",
            symbol=symbol,
            score=0,
            confidence=0.0,
            summary="No recent news available for analysis.",
            positive_factors=[],
            negative_factors=[],
            risk_flags=["No recent news articles found"],
            sources=[],
            needs_human_review=True,
            catalyst="none",
        )

    scores = [_headline_sentiment(a.headline) for a in articles]
    avg_score = round(sum(scores) / len(scores))
    catalyst = _detect_catalyst(articles)
    top = articles[0]
    sources = [
        AgentSource(title=a.headline, url=a.url or None, published_at=a.published_at)
        for a in articles[:5]
    ]
    positive = [a.headline for a, s in zip(articles, scores) if s > 0][:3]
    negative = [a.headline for a, s in zip(articles, scores) if s < 0][:3]

    return NewsAgentOutput(
        agent_name="news_agent",
        symbol=symbol,
        score=max(-100, min(100, avg_score)),
        confidence=round(min(1.0, 0.4 + len(articles) * 0.05), 2),
        summary=f"Recent news for {symbol} includes: {top.headline}",
        positive_factors=positive,
        negative_factors=negative,
        risk_flags=[],
        sources=sources,
        needs_human_review=False,
        catalyst=catalyst,  # type: ignore[arg-type]
    )


def _fusion_confidence(technical: AgentOutput, news: AgentOutput) -> float:
    if news.confidence == 0:
        return technical.confidence
    return round(min(1.0, (technical.confidence + news.confidence) / 2), 2)


def _fusion_risk_level(technical: AgentOutput, news: AgentOutput) -> str:
    if technical.score <= -70 or news.score <= -70:
        return "high"
    if news.needs_human_review or news.risk_flags:
        return "medium"
    return _risk_level(technical)


def fallback_fusion_v1(technical: AgentOutput, news: AgentOutput) -> FusionResult:
    # Day 6: technical + news only; renormalize 0.30 + 0.20 weights.
    weighted = 0.30 * technical.score + 0.20 * news.score
    final_score = max(-100, min(100, round(weighted / 0.50)))
    explanation = technical.summary
    if news.summary and news.confidence > 0:
        explanation = f"{technical.summary} {news.summary}"
    return FusionResult(
        final_score=final_score,
        signal_label=_signal_label(final_score),
        confidence=_fusion_confidence(technical, news),
        explanation=explanation.strip(),
        risk_level=_fusion_risk_level(technical, news),
        invalidation_condition=_invalidation(technical),
        recommended_mode="paper_trade_only",
    )


def _events_payload(events: list[MacroEvent]) -> list[dict]:
    return [event.model_dump(mode="json") for event in events]


def fallback_macro_agent(
    symbol: str,
    events: list[MacroEvent],
    bar_time: datetime,
) -> MacroAgentOutput:
    upcoming = _events_payload(events)
    if not events:
        return MacroAgentOutput(
            agent_name="macro_agent",
            symbol=symbol,
            score=0,
            confidence=0.5,
            summary="No major US macro releases in the lookahead window.",
            positive_factors=[],
            negative_factors=[],
            risk_flags=[],
            sources=[
                AgentSource(
                    title="Federal Reserve FOMC calendar",
                    url="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
                )
            ],
            needs_human_review=False,
            regime_label="neutral",
            upcoming_events=upcoming,
        )

    risk_flags: list[str] = []
    regime_label = "neutral"
    score = 0

    for event in events:
        hours = hours_until_event(bar_time, event)
        if hours < 0:
            continue
        if event.event_type == "fomc" and hours <= 24:
            regime_label = "event_risk_high"
            score = -60
            risk_flags.append(
                f"FOMC decision within {max(0, round(hours))} hours: {event.name}"
            )
            break
        if event.event_type in {"cpi", "jobs"} and hours <= 48:
            regime_label = "risk_off"
            score = min(score, -35)
            risk_flags.append(
                f"{event.name} within {max(0, round(hours))} hours"
            )
        elif event.impact == "high" and hours <= 48:
            score = min(score, -20)
            risk_flags.append(f"High-impact event soon: {event.name}")

    if regime_label == "neutral" and not risk_flags:
        summary = (
            f"Macro window for {symbol} has {len(events)} upcoming releases; "
            "no immediate high-risk Fed window."
        )
    elif regime_label == "event_risk_high":
        summary = (
            f"Elevated macro risk for {symbol}: FOMC decision is imminent. "
            "Consider reduced conviction or paper-trade only."
        )
    else:
        summary = (
            f"Macro backdrop for {symbol} is cautious with major data releases approaching."
        )

    return MacroAgentOutput(
        agent_name="macro_agent",
        symbol=symbol,
        score=max(-100, min(100, score)),
        confidence=0.7 if risk_flags else 0.5,
        summary=summary,
        positive_factors=[],
        negative_factors=risk_flags[:3],
        risk_flags=risk_flags,
        sources=[
            AgentSource(
                title="Federal Reserve FOMC calendar",
                url="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
            ),
            AgentSource(
                title="BLS release schedule",
                url="https://www.bls.gov/schedule/",
            ),
        ],
        needs_human_review=regime_label == "event_risk_high",
        regime_label=regime_label,  # type: ignore[arg-type]
        upcoming_events=upcoming,
    )


def _fusion_confidence_v2(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
) -> float:
    confidences = [c for c in (technical.confidence, news.confidence, macro.confidence) if c > 0]
    if not confidences:
        return technical.confidence
    blended = sum(confidences) / len(confidences)
    if macro.regime_label == "event_risk_high":
        blended = min(blended, 0.55)
    return round(min(1.0, blended), 2)


def _fusion_risk_level_v2(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
) -> str:
    if macro.regime_label == "event_risk_high":
        return "high"
    if macro.risk_flags or macro.regime_label == "risk_off":
        return "medium"
    return _fusion_risk_level(technical, news)


def fallback_fusion_v2(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
) -> FusionResult:
    # Day 7: technical + news + macro; renormalize 0.30 + 0.20 + 0.15 weights.
    weighted = 0.30 * technical.score + 0.20 * news.score + 0.15 * macro.score
    final_score = max(-100, min(100, round(weighted / 0.65)))
    parts = [technical.summary]
    if news.summary and news.confidence > 0:
        parts.append(news.summary)
    if macro.summary:
        parts.append(macro.summary)
    return FusionResult(
        final_score=final_score,
        signal_label=_signal_label(final_score),
        confidence=_fusion_confidence_v2(technical, news, macro),
        explanation=" ".join(parts).strip(),
        risk_level=_fusion_risk_level_v2(technical, news, macro),
        invalidation_condition=_invalidation(technical),
        recommended_mode="paper_trade_only",
    )
