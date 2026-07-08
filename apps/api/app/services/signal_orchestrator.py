import logging
from decimal import Decimal

from agents import (
    fetch_company_news,
    fetch_fundamentals,
    get_upcoming_macro_events,
    run_fusion_v4,
    run_fundamentals_agent,
    run_macro_agent,
    run_news_agent,
    run_risk_agent,
    run_technical_agent,
)
from agents.base import AgentOutput
from agents.technical_input import TechnicalSignalInput
from sqlalchemy.orm import Session

from app.config import settings
from app.models.agent_output import AgentOutputRecord
from app.models.signal_run import SignalRun
from app.models.technical_signal import TechnicalSignal

from app.services.email_alerts import send_signal_alert

logger = logging.getLogger(__name__)


def _technical_input(technical_signal: TechnicalSignal) -> TechnicalSignalInput:
    return TechnicalSignalInput(
        symbol=technical_signal.symbol,
        timeframe=technical_signal.timeframe,
        signal=technical_signal.signal,
        technical_score=technical_signal.technical_score,
        trend_score=technical_signal.trend_score,
        momentum_score=technical_signal.momentum_score,
        volume_score=technical_signal.volume_score,
        relative_volume=float(technical_signal.relative_volume),
        atr=float(technical_signal.atr) if technical_signal.atr is not None else None,
        bar_time=technical_signal.bar_time,
        source=technical_signal.source,
    )


def _agent_kwargs() -> dict[str, str | None]:
    api_key = settings.gemini_api_key.strip() or None
    if api_key is None:
        logger.warning("GEMINI_API_KEY not set — using fallback agents")
    return {"api_key": api_key, "model": settings.gemini_model}


def _store_agent_output(
    db: Session,
    *,
    signal_run_id,
    agent_output: AgentOutput,
) -> None:
    sources = [source.model_dump() for source in agent_output.sources]
    record = AgentOutputRecord(
        signal_run_id=signal_run_id,
        agent_name=agent_output.agent_name,
        symbol=agent_output.symbol,
        score=agent_output.score,
        confidence=Decimal(str(round(agent_output.confidence, 2))),
        summary=agent_output.summary,
        risks=agent_output.risk_flags,
        sources=sources,
        raw_json=agent_output.model_dump(mode="json"),
    )
    db.add(record)


def _store_fusion_output(
    db: Session,
    *,
    signal_run_id,
    symbol: str,
    fusion_result,
) -> None:
    record = AgentOutputRecord(
        signal_run_id=signal_run_id,
        agent_name="fusion_agent",
        symbol=symbol,
        score=fusion_result.final_score,
        confidence=Decimal(str(round(fusion_result.confidence, 2))),
        summary=fusion_result.explanation,
        risks=[],
        sources=[],
        raw_json=fusion_result.model_dump(mode="json"),
    )
    db.add(record)


def process_technical_signal(db: Session, technical_signal_id) -> SignalRun | None:
    technical_signal = db.get(TechnicalSignal, technical_signal_id)
    if technical_signal is None:
        return None

    agent_kwargs = _agent_kwargs()
    technical_input = _technical_input(technical_signal)
    technical_output = run_technical_agent(technical_input, **agent_kwargs)

    finnhub_key = settings.finnhub_api_key.strip()
    articles = fetch_company_news(
        technical_signal.symbol,
        finnhub_key,
        days_back=settings.news_lookback_days,
    )
    logger.info(
        "news fetch for %s: %d articles",
        technical_signal.symbol,
        len(articles),
    )

    news_output = run_news_agent(
        technical_signal.symbol,
        articles,
        **agent_kwargs,
    )

    macro_events = get_upcoming_macro_events(
        technical_signal.bar_time,
        days_ahead=settings.macro_lookahead_days,
        finnhub_api_key=finnhub_key,
    )
    macro_output = run_macro_agent(
        technical_signal.symbol,
        macro_events,
        technical_signal.bar_time,
        **agent_kwargs,
    )
    logger.info(
        "macro events for %s: %d upcoming, regime=%s",
        technical_signal.symbol,
        len(macro_events),
        macro_output.regime_label,
    )

    fundamentals_snapshot = fetch_fundamentals(
        technical_signal.symbol,
        technical_signal.bar_time,
        finnhub_api_key=finnhub_key,
    )
    fundamentals_output = run_fundamentals_agent(
        technical_signal.symbol,
        fundamentals_snapshot,
        technical_signal.bar_time,
        earnings_risk_hours=settings.earnings_risk_hours,
        **agent_kwargs,
    )
    logger.info(
        "fundamentals for %s: quality=%s, earnings_risk=%s",
        technical_signal.symbol,
        fundamentals_output.quality_label,
        fundamentals_output.earnings_risk_flag,
    )

    risk_output = run_risk_agent(
        technical_input,
        technical_output,
        news_output,
        macro_output,
        fundamentals_output,
        **agent_kwargs,
    )
    logger.info(
        "risk for %s: penalty=%d, cap=%s, no_trade=%s",
        technical_signal.symbol,
        risk_output.risk_penalty,
        risk_output.confidence_cap,
        risk_output.no_trade_flag,
    )

    fusion_result = run_fusion_v4(
        technical_output,
        news_output,
        macro_output,
        fundamentals_output,
        risk_output,
        **agent_kwargs,
    )

    signal_run = SignalRun(
        technical_signal_id=technical_signal.id,
        symbol=technical_signal.symbol,
        final_score=fusion_result.final_score,
        signal_label=fusion_result.signal_label,
        confidence=Decimal(str(round(fusion_result.confidence, 2))),
        explanation=fusion_result.explanation,
        risk_level=fusion_result.risk_level,
        invalidation_condition=fusion_result.invalidation_condition,
        recommended_mode=fusion_result.recommended_mode,
    )
    db.add(signal_run)
    db.flush()

    _store_agent_output(
        db,
        signal_run_id=signal_run.id,
        agent_output=technical_output,
    )
    _store_agent_output(
        db,
        signal_run_id=signal_run.id,
        agent_output=news_output,
    )
    _store_agent_output(
        db,
        signal_run_id=signal_run.id,
        agent_output=macro_output,
    )
    _store_agent_output(
        db,
        signal_run_id=signal_run.id,
        agent_output=fundamentals_output,
    )
    _store_agent_output(
        db,
        signal_run_id=signal_run.id,
        agent_output=risk_output,
    )
    _store_fusion_output(
        db,
        signal_run_id=signal_run.id,
        symbol=technical_signal.symbol,
        fusion_result=fusion_result,
    )

    db.commit()
    db.refresh(signal_run)

    try:
        send_signal_alert(db, signal_run)
    except Exception:
        logger.exception(
            "Alert dispatch failed for signal_run %s — signal persisted",
            signal_run.id,
        )

    return signal_run
