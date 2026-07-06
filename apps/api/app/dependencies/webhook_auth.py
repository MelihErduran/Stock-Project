import secrets

from fastapi import Header, HTTPException, Query, status

from app.config import settings


def verify_tradingview_secret(
    x_webhook_secret: str | None = Header(default=None),
    secret: str | None = Query(default=None),
) -> None:
    provided = x_webhook_secret or secret
    if provided is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing webhook secret",
        )

    if not secrets.compare_digest(provided, settings.tradingview_webhook_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook secret",
        )
