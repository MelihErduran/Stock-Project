from datetime import date
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field

from agents.base import AgentOutput

if TYPE_CHECKING:
    from agents.fundamentals_fetcher import FundamentalsSnapshot

QualityLabel = Literal["strong", "neutral", "weak", "earnings_risk_high"]


class FundamentalsMetrics(BaseModel):
    revenue_growth_pct: float | None = None
    eps_growth_pct: float | None = None
    gross_margin_pct: float | None = None
    operating_margin_pct: float | None = None
    debt_to_equity: float | None = None
    current_ratio: float | None = None
    pe_ratio: float | None = None
    free_cash_flow_margin_pct: float | None = None
    as_of_date: date | None = None

    @classmethod
    def from_snapshot(cls, snapshot: "FundamentalsSnapshot") -> "FundamentalsMetrics":
        return cls(
            revenue_growth_pct=snapshot.revenue_growth_pct,
            eps_growth_pct=snapshot.eps_growth_pct,
            gross_margin_pct=snapshot.gross_margin_pct,
            operating_margin_pct=snapshot.operating_margin_pct,
            debt_to_equity=snapshot.debt_to_equity,
            current_ratio=snapshot.current_ratio,
            pe_ratio=snapshot.pe_ratio,
            free_cash_flow_margin_pct=snapshot.free_cash_flow_margin_pct,
            as_of_date=snapshot.as_of_date,
        )


class FundamentalsAgentOutput(AgentOutput):
    quality_label: QualityLabel = Field(default="neutral")
    earnings_risk_flag: bool = Field(default=False)
    earnings_date: date | None = None
    metrics: FundamentalsMetrics = Field(default_factory=FundamentalsMetrics)
