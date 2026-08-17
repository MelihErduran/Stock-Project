import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

BROKER_CONNECTION_STATUSES = ("pending", "active", "broken", "disconnected")


class BrokerConnection(Base):
    __tablename__ = "broker_connections"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "snaptrade_account_id",
            name="uq_broker_connections_user_account",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(
        String(32), nullable=False, default="snaptrade"
    )
    broker_slug: Mapped[str] = mapped_column(
        String(32), nullable=False, default="ROBINHOOD"
    )
    snaptrade_user_id: Mapped[str] = mapped_column(String(128), nullable=False)
    snaptrade_user_secret_enc: Mapped[str] = mapped_column(Text, nullable=False)
    brokerage_authorization_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    snaptrade_account_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    account_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    portfolio_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("portfolios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_sync_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    user = relationship("User", back_populates="broker_connections")
    portfolio = relationship("Portfolio")
    lots = relationship(
        "BrokerLot",
        back_populates="connection",
        cascade="all, delete-orphan",
    )
