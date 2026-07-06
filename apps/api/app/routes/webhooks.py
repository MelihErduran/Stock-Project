from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies.webhook_auth import verify_tradingview_secret
from app.models.signal import Signal
from app.schemas.tradingview_webhook import (
    TradingViewWebhookRequest,
    TradingViewWebhookResponse,
)

router = APIRouter()


@router.post(
    "/webhooks/tradingview",
    status_code=201,
    response_model=TradingViewWebhookResponse,
)
def receive_tradingview_webhook(
    payload: TradingViewWebhookRequest,
    db: Session = Depends(get_db),
    _: None = Depends(verify_tradingview_secret),
) -> TradingViewWebhookResponse:
    signal = Signal(
        symbol=payload.symbol,
        signal_type=payload.signal_type,
        title=payload.title,
        summary=payload.summary,
        confidence=payload.confidence,
        source="tradingview",
    )
    db.add(signal)
    db.commit()
    db.refresh(signal)
    return TradingViewWebhookResponse(id=signal.id, status="created")
