from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

MACRO_TAGS = (
    "fed_sensitive",
    "defensive",
    "cyclical",
    "commodity",
    "other",
)
SECTOR_SOURCES = ("finnhub", "seed")


class SectorMetadata(Base):
    __tablename__ = "sector_metadata"

    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    company_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    sector: Mapped[str] = mapped_column(String(64), nullable=False, default="Unknown")
    industry: Mapped[str | None] = mapped_column(String(128), nullable=True)
    macro_tag: Mapped[str] = mapped_column(String(32), nullable=False, default="other")
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="seed")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )
