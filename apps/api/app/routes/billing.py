"""Stripe webhooks + Customer Portal for plan upgrade/downgrade."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.services.stripe_billing import (
    StripeConfigError,
    create_billing_portal_url,
    process_stripe_event,
    verify_stripe_webhook_signature,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["billing"])


class PortalSessionResponse(BaseModel):
    url: str


class PortalSessionRequest(BaseModel):
    return_url: str | None = Field(
        default=None,
        description="Where Stripe sends the user after managing billing",
    )


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    payload = await request.body()
    sig = request.headers.get("stripe-signature")
    try:
        verify_stripe_webhook_signature(payload, sig_header=sig)
    except StripeConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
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
        result = process_stripe_event(db, event)
    except Exception:
        logger.exception("stripe webhook handler failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook handler failed",
        ) from None

    return {"status": result}


@router.post("/v3/billing/portal", response_model=PortalSessionResponse)
def create_portal_session(
    payload: PortalSessionRequest | None = None,
    user: User = Depends(get_current_user),
) -> PortalSessionResponse:
    return_url = (payload.return_url if payload else None) or (
        f"{settings.app_base_url.rstrip('/')}/v3/dashboard"
    )
    try:
        url = create_billing_portal_url(user=user, return_url=return_url)
    except StripeConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("failed to create Stripe portal session")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not open Stripe Customer Portal",
        ) from exc
    return PortalSessionResponse(url=url)
