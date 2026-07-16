from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.models.alert import Alert


class AlertResponse(BaseModel):
    id: UUID
    signal_run_id: UUID | None
    symbol: str | None
    channel: str
    recipient: str
    subject: str
    status: Literal["pending", "sent", "failed", "skipped"] | str
    error_message: str | None
    sent_at: datetime | None
    created_at: datetime

    @classmethod
    def from_alert(cls, alert: Alert, symbol: str | None = None) -> "AlertResponse":
        return cls(
            id=alert.id,
            signal_run_id=alert.signal_run_id,
            symbol=symbol,
            channel=alert.channel,
            recipient=alert.recipient,
            subject=alert.subject,
            status=alert.status,  # type: ignore[arg-type]
            error_message=alert.error_message,
            sent_at=alert.sent_at,
            created_at=alert.created_at,
        )


class AlertsResponse(BaseModel):
    items: list[AlertResponse]
