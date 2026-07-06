from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.signal_run import SignalRun
from app.models.technical_signal import TechnicalSignal


def _signal_label(technical_signal: str, technical_score: int) -> str:
    if technical_signal == "bullish":
        return "strong_bullish" if technical_score >= 70 else "cautious_bullish"
    if technical_signal == "bearish":
        return "strong_bearish" if technical_score >= 70 else "cautious_bearish"
    return "neutral"


def _confidence(technical_score: int) -> Decimal:
    return Decimal(str(round(technical_score / 100, 2)))


def _risk_level(technical_signal: TechnicalSignal) -> str:
    if technical_signal.signal == "bearish" and technical_signal.technical_score >= 70:
        return "high"
    if abs(technical_signal.trend_score) + abs(technical_signal.momentum_score) == 0:
        return "medium"
    return "low"


def _explanation(technical_signal: TechnicalSignal) -> str:
    return (
        f"Technical layer: {technical_signal.signal} on {technical_signal.timeframe} "
        f"with score {technical_signal.technical_score}. "
        f"Trend {technical_signal.trend_score:+d}, momentum "
        f"{technical_signal.momentum_score:+d}, volume {technical_signal.volume_score:+d}. "
        f"Relative volume {technical_signal.relative_volume}x."
    )


def _invalidation(technical_signal: TechnicalSignal) -> str:
    if technical_signal.signal == "bullish":
        return "Signal weakens on a close below recent support or fading relative volume."
    if technical_signal.signal == "bearish":
        return "Signal weakens on a close back above the breakdown level."
    return "Signal remains neutral until trend and momentum align."


def process_technical_signal(db: Session, technical_signal_id) -> SignalRun | None:
    technical_signal = db.get(TechnicalSignal, technical_signal_id)
    if technical_signal is None:
        return None

    signal_label = _signal_label(technical_signal.signal, technical_signal.technical_score)
    signal_run = SignalRun(
        technical_signal_id=technical_signal.id,
        symbol=technical_signal.symbol,
        final_score=technical_signal.technical_score,
        signal_label=signal_label,
        confidence=_confidence(technical_signal.technical_score),
        explanation=_explanation(technical_signal),
        risk_level=_risk_level(technical_signal),
        invalidation_condition=_invalidation(technical_signal),
        recommended_mode="paper_trade_only",
    )
    db.add(signal_run)
    db.commit()
    db.refresh(signal_run)
    return signal_run
