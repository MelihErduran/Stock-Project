import logging
from decimal import Decimal

from agents import run_signal_pipeline
from agents.llm_config import live_api_key_name, normalize_provider, resolve_llm_credentials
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


def _store_agent_output(
    db: Session,
    *,
    signal_run_id,
    agent_output,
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

    llm_provider = normalize_provider(settings.llm_provider)
    api_key, model, llm_provider = resolve_llm_credentials(
        llm_provider=llm_provider,
        gemini_api_key=settings.gemini_api_key,
        gemini_model=settings.gemini_model,
        xai_api_key=settings.xai_api_key,
        xai_model=settings.xai_model,
    )
    if api_key is None:
        logger.warning(
            "%s not set — using fallback agents",
            live_api_key_name(llm_provider),
        )

    result = run_signal_pipeline(
        _technical_input(technical_signal),
        finnhub_api_key=settings.finnhub_api_key.strip(),
        news_lookback_days=settings.news_lookback_days,
        macro_lookahead_days=settings.macro_lookahead_days,
        earnings_risk_hours=settings.earnings_risk_hours,
        api_key=api_key,
        model=model,
        llm_provider=llm_provider,
    )

    fusion_result = result.fusion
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

    for agent_output in (
        result.technical,
        result.news,
        result.macro,
        result.fundamentals,
        result.risk,
    ):
        _store_agent_output(
            db,
            signal_run_id=signal_run.id,
            agent_output=agent_output,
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
