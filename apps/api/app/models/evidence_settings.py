import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Integer, Numeric, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

EVIDENCE_SETTINGS_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")


class EvidenceSettings(Base):
    __tablename__ = "evidence_settings"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=EVIDENCE_SETTINGS_ID
    )
    active_users: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    revenue_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
