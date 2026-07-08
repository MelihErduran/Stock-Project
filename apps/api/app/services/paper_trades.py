from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.paper_trade import PaperTrade
from app.models.signal_run import SignalRun
from app.models.technical_signal import TechnicalSignal
from app.services.price_model import resolve_entry_price, simulate_exit_price_gbm

BEARISH_LABELS = {"cautious_bearish", "strong_bearish"}


def direction_from_signal_label(signal_label: str) -> str:
    if signal_label in BEARISH_LABELS:
        return "short"
    return "long"


def compute_pnl_percent(
    direction: str, entry_price: Decimal, exit_price: Decimal
) -> Decimal:
    if entry_price == 0:
        raise HTTPException(status_code=400, detail="Entry price must be greater than zero")
    if direction == "short":
        return ((entry_price - exit_price) / entry_price * Decimal("100")).quantize(
            Decimal("0.0001")
        )
    return ((exit_price - entry_price) / entry_price * Decimal("100")).quantize(
        Decimal("0.0001")
    )


def get_technical_signal(
    db: Session, signal_run: SignalRun
) -> TechnicalSignal | None:
    if signal_run.technical_signal_id is None:
        return None
    return db.get(TechnicalSignal, signal_run.technical_signal_id)


def derived_entry_price(db: Session, signal_run: SignalRun) -> Decimal | None:
    technical_signal = get_technical_signal(db, signal_run)
    return resolve_entry_price(signal_run.symbol, technical_signal)


def estimate_exit_price(
    db: Session,
    trade: PaperTrade,
    exit_time: datetime | None = None,
) -> Decimal:
    signal_run = db.get(SignalRun, trade.signal_run_id)
    if signal_run is None:
        raise HTTPException(status_code=404, detail="Linked signal not found")

    technical_signal = get_technical_signal(db, signal_run)
    atr = technical_signal.atr if technical_signal is not None else None
    when = exit_time or datetime.now(timezone.utc)

    return simulate_exit_price_gbm(
        entry_price=trade.entry_price,
        final_score=signal_run.final_score,
        atr=atr,
        entry_time=trade.entry_time,
        exit_time=when,
        seed=str(trade.id),
    )


def get_latest_paper_trade(
    db: Session, signal_run_id: UUID
) -> PaperTrade | None:
    return db.scalars(
        select(PaperTrade)
        .where(PaperTrade.signal_run_id == signal_run_id)
        .order_by(PaperTrade.created_at.desc())
        .limit(1)
    ).first()


def open_paper_trade(
    db: Session,
    signal_run_id: UUID,
    entry_price: Decimal | None,
) -> PaperTrade:
    signal_run = db.get(SignalRun, signal_run_id)
    if signal_run is None:
        raise HTTPException(status_code=404, detail="Signal not found")

    if signal_run.signal_label == "high_risk_no_trade":
        raise HTTPException(
            status_code=400,
            detail="Cannot open paper trade on a high-risk watch-only signal",
        )
    if signal_run.recommended_mode == "watch_only":
        raise HTTPException(
            status_code=400,
            detail="Cannot open paper trade on a watch-only signal",
        )

    existing_open = db.scalars(
        select(PaperTrade)
        .where(
            PaperTrade.signal_run_id == signal_run_id,
            PaperTrade.status == "open",
        )
        .limit(1)
    ).first()
    if existing_open is not None:
        raise HTTPException(
            status_code=409,
            detail="An open paper trade already exists for this signal",
        )

    resolved_entry_price = entry_price or derived_entry_price(db, signal_run)
    if resolved_entry_price is None:
        raise HTTPException(
            status_code=400,
            detail="Unable to derive entry price for this symbol",
        )

    trade = PaperTrade(
        signal_run_id=signal_run_id,
        symbol=signal_run.symbol,
        direction=direction_from_signal_label(signal_run.signal_label),
        entry_price=resolved_entry_price,
        entry_time=datetime.now(timezone.utc),
        status="open",
    )
    db.add(trade)
    db.commit()
    db.refresh(trade)
    return trade


def close_paper_trade(
    db: Session,
    trade_id: UUID,
    exit_price: Decimal | None,
) -> PaperTrade:
    trade = db.get(PaperTrade, trade_id)
    if trade is None:
        raise HTTPException(status_code=404, detail="Paper trade not found")
    if trade.status != "open":
        raise HTTPException(status_code=400, detail="Paper trade is already closed")

    exit_time = datetime.now(timezone.utc)
    resolved_exit_price = exit_price or estimate_exit_price(db, trade, exit_time)

    trade.exit_price = resolved_exit_price
    trade.exit_time = exit_time
    trade.status = "closed"
    trade.pnl_percent = compute_pnl_percent(
        trade.direction, trade.entry_price, resolved_exit_price
    )
    db.commit()
    db.refresh(trade)
    return trade
