import secrets

from fastapi import Header, HTTPException, status

from app.config import settings


def verify_tradingview_secret(
    x_webhook_secret: str | None = Header(default=None),
) -> None:
    if x_webhook_secret is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing webhook secret",
        )

    if not secrets.compare_digest(
        x_webhook_secret, settings.tradingview_webhook_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook secret",
        )
