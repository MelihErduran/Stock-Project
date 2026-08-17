from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.db import SessionLocal, get_db
from app.dependencies.webhook_auth import verify_tradingview_secret
from app.models.technical_signal import TechnicalSignal
from app.schemas.tradingview_webhook import (
    TradingViewWebhookRequest,
    TradingViewWebhookResponse,
)
from app.services.signal_orchestrator import process_technical_signal
from app.services.snaptrade_webhooks import (
    process_snaptrade_event,
    verify_snaptrade_webhook_signature,
)

router = APIRouter()


def _run_orchestrator(technical_signal_id: UUID) -> None:
    db = SessionLocal()
    try:
        process_technical_signal(db, technical_signal_id)
    finally:
        db.close()


@router.post(
    "/webhooks/tradingview",
    status_code=202,
    response_model=TradingViewWebhookResponse,
)
def receive_tradingview_webhook(
    payload: TradingViewWebhookRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    _: None = Depends(verify_tradingview_secret),
) -> TradingViewWebhookResponse:
    technical_signal = TechnicalSignal(
        symbol=payload.symbol,
        source="tradingview",
        timeframe=payload.timeframe,
        signal=payload.signal,
        technical_score=payload.technical_score,
        trend_score=payload.trend_score,
        momentum_score=payload.momentum_score,
        volume_score=payload.volume_score,
        relative_volume=payload.relative_volume,
        atr=payload.atr,
        price=payload.price,
        bar_time=payload.bar_time,
    )
    db.add(technical_signal)
    db.commit()
    db.refresh(technical_signal)

    background_tasks.add_task(_run_orchestrator, technical_signal.id)
    return TradingViewWebhookResponse(id=technical_signal.id, status="accepted")


@router.post("/webhooks/snaptrade")
async def receive_snaptrade_webhook(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    import json
    import logging

    logger = logging.getLogger(__name__)
    payload = await request.body()
    signature = request.headers.get("Signature") or request.headers.get("signature")
    try:
        verify_snaptrade_webhook_signature(payload, signature_header=signature)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    try:
        event = json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload",
        ) from exc

    if not isinstance(event, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid event payload",
        )

    try:
        return process_snaptrade_event(db, event)
    except Exception:
        logger.exception("snaptrade webhook handler failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook handler failed",
        ) from None
