from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.position import Position
from app.schemas.portfolio import (
    BulkPositionInput,
    BulkPositionsResponse,
    BulkRejectedRow,
    PositionResponse,
)
from app.services.csv_positions import ParsedBulkPositions, parse_position_rows


def bulk_inputs_to_parsed(
    positions: list[BulkPositionInput],
) -> ParsedBulkPositions:
    rows: list[dict[str, str]] = []
    for item in positions:
        rows.append(
            {
                "symbol": item.symbol,
                "shares": "" if item.shares is None else str(item.shares),
                "cost_basis_per_share": (
                    ""
                    if item.cost_basis_per_share is None
                    else str(item.cost_basis_per_share)
                ),
                "acquired_date": (
                    ""
                    if item.acquired_date is None
                    else (
                        item.acquired_date.isoformat()
                        if hasattr(item.acquired_date, "isoformat")
                        else str(item.acquired_date)
                    )
                ),
            }
        )
    return parse_position_rows(rows, start_row=1)


def apply_bulk_positions(
    db: Session,
    *,
    portfolio_id: UUID,
    mode: str,
    parsed: ParsedBulkPositions,
    source: str | None = None,
) -> BulkPositionsResponse:
    existing = {
        position.symbol: position
        for position in db.scalars(
            select(Position).where(Position.portfolio_id == portfolio_id)
        ).all()
    }

    accepted_symbols = {item.symbol for item in parsed.accepted}

    if mode == "replace":
        for symbol, position in list(existing.items()):
            if symbol not in accepted_symbols:
                db.delete(position)
                existing.pop(symbol, None)

    accepted_models: list[Position] = []
    for item in parsed.accepted:
        current = existing.get(item.symbol)
        if current is None:
            current = Position(
                portfolio_id=portfolio_id,
                symbol=item.symbol,
                shares=item.shares,
                cost_basis_per_share=item.cost_basis_per_share,
                acquired_date=item.acquired_date,
                source=source or "manual",
            )
            db.add(current)
            existing[item.symbol] = current
        else:
            current.shares = item.shares
            current.cost_basis_per_share = item.cost_basis_per_share
            current.acquired_date = item.acquired_date
            if source is not None:
                current.source = source
        accepted_models.append(current)

    db.commit()
    for model in accepted_models:
        db.refresh(model)

    return BulkPositionsResponse(
        accepted=[PositionResponse.model_validate(model) for model in accepted_models],
        rejected=[
            BulkRejectedRow(row=row.row, symbol=row.symbol, reason=row.reason)
            for row in parsed.rejected
        ],
        warnings=list(parsed.warnings),
    )
