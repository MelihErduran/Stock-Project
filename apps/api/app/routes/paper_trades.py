from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.paper_trade import PaperTrade
from app.schemas.paper_trade import (
    PaperTradeCloseRequest,
    PaperTradeCreateRequest,
    PaperTradeResponse,
    PaperTradesResponse,
)
from app.services.paper_trades import (
    close_paper_trade,
    estimate_exit_price,
    open_paper_trade,
)

router = APIRouter()


def _to_response(db: Session, trade: PaperTrade) -> PaperTradeResponse:
    estimated_exit = None
    if trade.status == "open":
        estimated_exit = estimate_exit_price(db, trade)
    return PaperTradeResponse.from_trade(
        trade,
        estimated_exit_price=estimated_exit,
    )


@router.post("/paper-trades", response_model=PaperTradeResponse, status_code=201)
def create_paper_trade(
    payload: PaperTradeCreateRequest,
    db: Session = Depends(get_db),
) -> PaperTradeResponse:
    trade = open_paper_trade(db, payload.signal_run_id, payload.entry_price)
    return _to_response(db, trade)


@router.get("/paper-trades", response_model=PaperTradesResponse)
def list_paper_trades(
    status: Literal["open", "closed"] | None = Query(default=None),
    db: Session = Depends(get_db),
) -> PaperTradesResponse:
    query = select(PaperTrade).order_by(PaperTrade.created_at.desc())
    if status is not None:
        query = query.where(PaperTrade.status == status)
    items = db.scalars(query).all()
    return PaperTradesResponse(items=[_to_response(db, item) for item in items])


@router.patch("/paper-trades/{trade_id}/close", response_model=PaperTradeResponse)
def close_trade(
    trade_id: UUID,
    payload: PaperTradeCloseRequest,
    db: Session = Depends(get_db),
) -> PaperTradeResponse:
    trade = close_paper_trade(db, trade_id, payload.exit_price)
    return _to_response(db, trade)
