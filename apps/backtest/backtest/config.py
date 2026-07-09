from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from agents.fusion_weights import FusionWeights

AgentMode = Literal["auto", "live", "fallback"]
LlmProvider = Literal["gemini", "grok"]


@dataclass
class PineParams:
    ema_fast_len: int = 9
    ema_slow_len: int = 21
    rsi_len: int = 14
    macd_fast: int = 12
    macd_slow: int = 26
    macd_signal: int = 9
    rel_vol_len: int = 20
    rel_vol_threshold: float = 2.0
    atr_len: int = 14
    bullish_cutoff: int = 60
    bearish_cutoff: int = 40


@dataclass
class BacktestConfig:
    symbols: list[str] = field(default_factory=lambda: ["NVDA"])
    start_date: date = date(2023, 1, 1)
    end_date: date = date(2025, 6, 1)
    timeframe: str = "1D"
    horizon_days: int = 5
    horizons: tuple[int, ...] = (1, 5, 20)
    finnhub_api_key: str = ""
    news_lookback_days: int = 7
    macro_lookahead_days: int = 14
    earnings_risk_hours: int = 48
    agent_mode: AgentMode = "auto"
    llm_provider: LlmProvider = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    xai_api_key: str = ""
    xai_model: str = "grok-3-mini"
    use_cache: bool = True
    max_events: int | None = None
    llm_delay_ms: int = 200
    fusion_weights: FusionWeights = field(default_factory=FusionWeights)
    pine: PineParams = field(default_factory=PineParams)
    benchmarks: tuple[str, ...] = ("SPY", "QQQ")
    validation_split: float = 0.2
