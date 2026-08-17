"""Sync SnapTrade holdings into a broker-owned portfolio (replace mode)."""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.broker_connection import BrokerConnection
from app.models.broker_lot import BrokerLot
from app.models.portfolio import Portfolio
from app.models.user import User
from app.services.bulk_positions import apply_bulk_positions
from app.services.csv_positions import parse_position_rows
from app.services.portfolio_evaluator import enqueue_position_change_reeval
from app.services import snaptrade as snaptrade_client

logger = logging.getLogger(__name__)


def _to_decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _to_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    text = str(value).strip()
    if "T" in text:
        text = text.split("T", 1)[0]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _weighted_avg_cost(lots: list[BrokerLot]) -> Decimal | None:
    total_units = Decimal("0")
    total_cost = Decimal("0")
    for lot in lots:
        if lot.units <= 0:
            continue
        total_units += lot.units
        total_cost += lot.units * lot.price
    if total_units <= 0:
        return None
    return (total_cost / total_units).quantize(Decimal("0.0001"))


def _upsert_lots(
    db: Session,
    *,
    connection: BrokerConnection,
    portfolio_id,
    activities: list[dict[str, Any]],
) -> list[BrokerLot]:
    existing = {
        lot.snaptrade_activity_id: lot
        for lot in db.scalars(
            select(BrokerLot).where(
                BrokerLot.broker_connection_id == connection.id
            )
        ).all()
    }
    upserted: list[BrokerLot] = []
    for activity in activities:
        activity_id = str(activity["id"])
        symbol = activity.get("symbol")
        if not symbol:
            continue
        trade_date = _to_date(activity.get("trade_date"))
        price = _to_decimal(activity.get("price"))
        units = _to_decimal(activity.get("units"))
        if trade_date is None or price is None or units is None:
            continue
        if units <= 0:
            continue
        current = existing.get(activity_id)
        if current is None:
            current = BrokerLot(
                broker_connection_id=connection.id,
                portfolio_id=portfolio_id,
                symbol=str(symbol).upper(),
                trade_date=trade_date,
                price=price,
                units=units,
                snaptrade_activity_id=activity_id,
            )
            db.add(current)
            existing[activity_id] = current
        else:
            current.symbol = str(symbol).upper()
            current.trade_date = trade_date
            current.price = price
            current.units = units
            current.portfolio_id = portfolio_id
        upserted.append(current)
    db.flush()
    return upserted


def sync_connection(db: Session, connection: BrokerConnection) -> dict[str, Any]:
    """Fetch SnapTrade positions + BUY activities and replace portfolio holdings."""
    if connection.portfolio_id is None:
        raise ValueError("broker connection has no portfolio_id")
    if not connection.snaptrade_account_id:
        raise ValueError("broker connection has no snaptrade_account_id")

    portfolio = db.get(Portfolio, connection.portfolio_id)
    if portfolio is None:
        raise ValueError(f"portfolio {connection.portfolio_id} not found")

    account_id = connection.snaptrade_account_id
    try:
        positions = snaptrade_client.list_positions(connection, account_id)
        start_date: date | None = None
        if connection.last_synced_at is not None:
            start_date = connection.last_synced_at.date()
        activities = snaptrade_client.list_activities(
            connection,
            account_id,
            start_date=start_date,
        )
        _upsert_lots(
            db,
            connection=connection,
            portfolio_id=portfolio.id,
            activities=activities,
        )

        lots_by_symbol: dict[str, list[BrokerLot]] = {}
        for lot in db.scalars(
            select(BrokerLot).where(BrokerLot.broker_connection_id == connection.id)
        ).all():
            lots_by_symbol.setdefault(lot.symbol, []).append(lot)

        rows: list[dict[str, str]] = []
        for position in positions:
            units = _to_decimal(position.get("units"))
            if units is None or units <= 0:
                continue
            symbol = str(position["symbol"]).upper()
            avg = _to_decimal(position.get("average_purchase_price"))
            symbol_lots = lots_by_symbol.get(symbol, [])
            if avg is None:
                avg = _weighted_avg_cost(symbol_lots)
            if avg is None:
                avg = Decimal("0")
            acquired: date | None = None
            if symbol_lots:
                acquired = min(lot.trade_date for lot in symbol_lots)
            rows.append(
                {
                    "symbol": symbol,
                    "shares": str(units),
                    "cost_basis_per_share": str(avg),
                    "acquired_date": acquired.isoformat() if acquired else "",
                }
            )

        parsed = parse_position_rows(rows, start_row=1)
        result = apply_bulk_positions(
            db,
            portfolio_id=portfolio.id,
            mode="replace",
            parsed=parsed,
            source="robinhood",
        )

        connection.last_synced_at = datetime.now(timezone.utc)
        connection.last_sync_error = None
        if connection.status != "disconnected":
            connection.status = "active"
        db.commit()
        db.refresh(connection)

        user = db.get(User, connection.user_id)
        if user is not None:
            # Re-load portfolio with positions for re-eval enqueue.
            portfolio = db.get(Portfolio, portfolio.id)
            if portfolio is not None:
                enqueue_position_change_reeval(
                    db,
                    portfolio=portfolio,
                    plan=user.plan,
                )

        logger.info(
            "broker sync complete connection=%s accepted=%s rejected=%s",
            connection.id,
            len(result.accepted),
            len(result.rejected),
        )
        return {
            "accepted": len(result.accepted),
            "rejected": len(result.rejected),
            "warnings": list(result.warnings),
        }
    except Exception as exc:
        logger.exception("broker sync failed connection=%s", connection.id)
        connection.last_sync_error = str(exc)
        connection.status = "broken"
        db.commit()
        raise
