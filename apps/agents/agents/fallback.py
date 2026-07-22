from datetime import datetime

from agents.base import AgentOutput, AgentSource
from agents.fusion_result import FusionResult
from agents.fusion_weights import FusionWeights
from agents.fundamentals_fetcher import FundamentalsSnapshot, hours_until_earnings
from agents.fundamentals_output import FundamentalsAgentOutput, FundamentalsMetrics
from agents.macro_calendar import MacroEvent, hours_until_event
from agents.macro_output import MacroAgentOutput
from agents.news_fetcher import NewsArticle
from agents.news_output import NewsAgentOutput
from agents.risk_output import RiskAgentOutput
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


def fallback_macro_agent(
    symbol: str,
    events: list[MacroEvent],
    bar_time: datetime,
) -> MacroAgentOutput:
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
            upcoming_events=[],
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
        upcoming_events=events,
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


def fallback_fundamentals_agent(
    symbol: str,
    snapshot: FundamentalsSnapshot | None,
    bar_time: datetime,
    *,
    earnings_risk_hours: int = 48,
) -> FundamentalsAgentOutput:
    if snapshot is None:
        return FundamentalsAgentOutput(
            agent_name="fundamentals_agent",
            symbol=symbol,
            score=0,
            confidence=0.4,
            summary=(
                f"No fundamentals data available for {symbol}. "
                "Quality assessment is limited to technical and news context."
            ),
            positive_factors=[],
            negative_factors=[],
            risk_flags=[],
            sources=[
                AgentSource(
                    title="SEC EDGAR",
                    url="https://www.sec.gov/edgar/searchedgar/companysearch",
                )
            ],
            needs_human_review=True,
            quality_label="neutral",
            earnings_risk_flag=False,
            earnings_date=None,
            metrics=FundamentalsMetrics(),
        )

    metrics = FundamentalsMetrics.from_snapshot(snapshot)
    risk_flags: list[str] = []
    quality_label = "neutral"
    score = 0
    earnings_risk_flag = False

    if snapshot.earnings_date is not None:
        hours = hours_until_earnings(bar_time, snapshot.earnings_date)
        if 0 <= hours <= earnings_risk_hours:
            quality_label = "earnings_risk_high"
            earnings_risk_flag = True
            score = -50
            risk_flags.append(
                f"Earnings within {max(0, round(hours))} hours ({snapshot.earnings_date.isoformat()})"
            )

    if not earnings_risk_flag:
        rev = snapshot.revenue_growth_pct
        eps = snapshot.eps_growth_pct
        margin = snapshot.operating_margin_pct
        debt = snapshot.debt_to_equity

        strong = (
            rev is not None
            and rev > 15
            and (eps is None or eps > 0)
            and (margin is None or margin > 15)
            and (debt is None or debt < 1.5)
        )
        weak = (
            (rev is not None and rev < 0)
            or (eps is not None and eps < -5)
            or (margin is not None and margin < 10)
            or (debt is not None and debt > 2.0)
        )

        if strong:
            quality_label = "strong"
            score = 40
        elif weak:
            quality_label = "weak"
            score = -35
            risk_flags.append("Deteriorating or weak fundamental metrics")

    if earnings_risk_flag:
        summary = (
            f"Elevated earnings risk for {symbol}: report date is imminent. "
            "Fundamentals may shift sharply after the release."
        )
    elif quality_label == "strong":
        summary = (
            f"{symbol} shows solid revenue growth and healthy margins "
            f"(data as of {snapshot.as_of_date.isoformat()})."
        )
    elif quality_label == "weak":
        summary = (
            f"{symbol} fundamentals look weak with slowing growth or margin pressure "
            f"(data as of {snapshot.as_of_date.isoformat()})."
        )
    else:
        summary = (
            f"{symbol} fundamentals are mixed or average "
            f"(data as of {snapshot.as_of_date.isoformat()})."
        )

    return FundamentalsAgentOutput(
        agent_name="fundamentals_agent",
        symbol=symbol,
        score=max(-100, min(100, score)),
        confidence=0.65 if snapshot.source == "finnhub" else 0.55,
        summary=summary,
        positive_factors=[],
        negative_factors=risk_flags[:3],
        risk_flags=risk_flags,
        sources=[
            AgentSource(
                title="Finnhub fundamentals",
                url="https://finnhub.io/docs/api",
            ),
            AgentSource(
                title="SEC EDGAR",
                url="https://www.sec.gov/edgar/searchedgar/companysearch",
            ),
        ],
        needs_human_review=earnings_risk_flag,
        quality_label=quality_label,  # type: ignore[arg-type]
        earnings_risk_flag=earnings_risk_flag,
        earnings_date=snapshot.earnings_date,
        metrics=metrics,
    )


def _fusion_confidence_v3(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
) -> float:
    confidences = [
        c
        for c in (
            technical.confidence,
            news.confidence,
            macro.confidence,
            fundamentals.confidence,
        )
        if c > 0
    ]
    if not confidences:
        return technical.confidence
    blended = sum(confidences) / len(confidences)
    if macro.regime_label == "event_risk_high":
        blended = min(blended, 0.55)
    if fundamentals.earnings_risk_flag:
        blended = min(blended, 0.60)
    return round(min(1.0, blended), 2)


def _fusion_risk_level_v3(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
) -> str:
    if macro.regime_label == "event_risk_high" or fundamentals.earnings_risk_flag:
        return "high"
    if macro.risk_flags or macro.regime_label == "risk_off" or fundamentals.risk_flags:
        return "medium"
    return _fusion_risk_level(technical, news)


def fallback_fusion_v3(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
) -> FusionResult:
    # Day 8: technical + news + macro + fundamentals; renormalize over 0.80.
    weighted = (
        0.30 * technical.score
        + 0.20 * news.score
        + 0.15 * macro.score
        + 0.15 * fundamentals.score
    )
    final_score = max(-100, min(100, round(weighted / 0.80)))
    parts = [technical.summary]
    if news.summary and news.confidence > 0:
        parts.append(news.summary)
    if macro.summary:
        parts.append(macro.summary)
    if fundamentals.summary:
        parts.append(fundamentals.summary)
    return FusionResult(
        final_score=final_score,
        signal_label=_signal_label(final_score),
        confidence=_fusion_confidence_v3(technical, news, macro, fundamentals),
        explanation=" ".join(parts).strip(),
        risk_level=_fusion_risk_level_v3(technical, news, macro, fundamentals),
        invalidation_condition=_invalidation(technical),
        recommended_mode="paper_trade_only",
    )


def fallback_risk_agent(
    technical_input: TechnicalSignalInput,
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
) -> RiskAgentOutput:
    risk_factors: list[str] = []
    penalty = 0
    confidence_cap: float | None = None
    needs_review = False

    if macro.regime_label == "event_risk_high":
        penalty += 45
        confidence_cap = 0.55
        risk_factors.append("FOMC decision within 24 hours")

    if fundamentals.earnings_risk_flag:
        penalty += 35
        cap = 0.60
        confidence_cap = cap if confidence_cap is None else min(confidence_cap, cap)
        risk_factors.append("Earnings report within 48 hours")

    if technical_input.relative_volume < 1.0:
        penalty += 15
        risk_factors.append(
            f"Low relative volume ({technical_input.relative_volume:.2f}x)"
        )

    agent_scores = [technical.score, news.score, macro.score, fundamentals.score]
    score_spread = max(agent_scores) - min(agent_scores)
    bullish = sum(1 for s in agent_scores if s > 20)
    bearish = sum(1 for s in agent_scores if s < -20)
    if score_spread > 80 or (bullish >= 2 and bearish >= 2):
        penalty += 20
        risk_factors.append("High agent disagreement across inputs")

    if news.needs_human_review or news.confidence == 0:
        penalty += 10
        needs_review = True
        risk_factors.append("Weak or missing news coverage")

    if fundamentals.needs_human_review:
        penalty += 10
        needs_review = True
        risk_factors.append("Limited fundamentals data")

    if technical_input.atr is not None and technical_input.atr > 15:
        penalty += 10
        risk_factors.append("Elevated volatility (ATR)")

    penalty = min(100, penalty)

    no_trade = (
        macro.regime_label == "event_risk_high"
        or penalty >= 70
        or (fundamentals.earnings_risk_flag and len(risk_factors) >= 2)
    )

    if no_trade:
        risk_note = (
            "High-risk window detected. Recommend watch only - "
            "avoid new directional trades until conditions clear."
        )
    elif penalty >= 40:
        risk_note = (
            "Elevated risk factors present. Reduce conviction and "
            "prefer paper-trade evaluation only."
        )
    elif penalty > 0:
        risk_note = "Moderate risk factors present - proceed with caution."
    else:
        risk_note = "Risk profile is acceptable for paper-trade evaluation."

    return RiskAgentOutput(
        agent_name="risk_agent",
        symbol=technical.symbol,
        score=-penalty,
        confidence=0.65 if penalty < 40 else 0.45,
        summary=risk_note,
        positive_factors=[],
        negative_factors=risk_factors[:3],
        risk_flags=risk_factors,
        sources=[],
        needs_human_review=needs_review or no_trade,
        risk_penalty=penalty,
        confidence_cap=confidence_cap,
        no_trade_flag=no_trade,
        risk_factors=risk_factors,
        risk_note=risk_note,
    )


def _fusion_confidence_v4(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
    risk: RiskAgentOutput,
) -> float:
    confidences = [
        c
        for c in (
            technical.confidence,
            news.confidence,
            macro.confidence,
            fundamentals.confidence,
        )
        if c > 0
    ]
    if not confidences:
        blended = technical.confidence
    else:
        blended = sum(confidences) / len(confidences)
    if risk.confidence_cap is not None:
        blended = min(blended, risk.confidence_cap)
    return round(min(1.0, blended), 2)


def _fusion_risk_level_v4(risk: RiskAgentOutput) -> str:
    if risk.no_trade_flag or risk.risk_penalty >= 70:
        return "high"
    if risk.risk_penalty >= 35 or risk.risk_factors:
        return "medium"
    return "low"


def fallback_fusion_v4(
    technical: AgentOutput,
    news: AgentOutput,
    macro: MacroAgentOutput,
    fundamentals: FundamentalsAgentOutput,
    risk: RiskAgentOutput,
    *,
    weights: FusionWeights | None = None,
    horizon: str | None = None,
) -> FusionResult:
    from agents.fusion_weights import Horizon
    from agents.horizon_explanation import HORIZON_LEADS, compose_horizon_explanation

    w = weights or FusionWeights()
    base = (
        w.technical * technical.score
        + w.news * news.score
        + w.macro * macro.score
        + w.fundamentals * fundamentals.score
    )
    final_score = max(-100, min(100, round(base - w.risk_penalty * risk.risk_penalty)))

    resolved: Horizon | None = horizon if horizon in HORIZON_LEADS else None
    if resolved is not None:
        explanation = compose_horizon_explanation(
            technical,
            news,
            macro,
            fundamentals,
            risk,
            horizon=resolved,
            weights=w,
        )
    else:
        parts = [technical.summary]
        if news.summary and news.confidence > 0:
            parts.append(news.summary)
        if macro.summary:
            parts.append(macro.summary)
        if fundamentals.summary:
            parts.append(fundamentals.summary)
        if risk.risk_note:
            parts.append(risk.risk_note)
        explanation = " ".join(parts).strip()

    if risk.no_trade_flag:
        return FusionResult(
            final_score=final_score,
            signal_label="high_risk_no_trade",
            confidence=_fusion_confidence_v4(
                technical, news, macro, fundamentals, risk
            ),
            explanation=explanation,
            risk_level="high",
            invalidation_condition=(
                "Watch only until macro/earnings risk clears or agents realign."
            ),
            recommended_mode="watch_only",
        )

    return FusionResult(
        final_score=final_score,
        signal_label=_signal_label(final_score),
        confidence=_fusion_confidence_v4(
            technical, news, macro, fundamentals, risk
        ),
        explanation=explanation,
        risk_level=_fusion_risk_level_v4(risk),
        invalidation_condition=_invalidation(technical),
        recommended_mode="paper_trade_only",
    )
