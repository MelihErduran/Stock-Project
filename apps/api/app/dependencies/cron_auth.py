"""Shared secret auth for Cloud Scheduler / internal cron HTTP triggers."""

import secrets

from fastapi import Header, HTTPException, Query, status

from app.config import settings


def verify_cron_secret(
    x_cron_secret: str | None = Header(default=None, alias="X-Cron-Secret"),
    secret: str | None = Query(default=None),
) -> None:
    expected = settings.cron_secret.strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="CRON_SECRET is not configured",
        )

    provided = x_cron_secret or secret
    if provided is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing cron secret",
        )

    if not secrets.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid cron secret",
        )
