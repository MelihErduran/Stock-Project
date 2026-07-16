from dataclasses import dataclass
from typing import Literal

Horizon = Literal["1d", "5d", "20d"]


@dataclass(frozen=True)
class FusionWeights:
    technical: float = 0.30
    news: float = 0.20
    macro: float = 0.15
    fundamentals: float = 0.15
    risk_penalty: float = 0.20


# Spec §9.3 balanced defaults. Aggressive/conservative presets are reserved for later.
BALANCED_HORIZON_WEIGHTS: dict[Horizon, FusionWeights] = {
    "1d": FusionWeights(
        technical=0.45,
        news=0.25,
        macro=0.15,
        fundamentals=0.05,
        risk_penalty=0.20,
    ),
    "5d": FusionWeights(
        technical=0.30,
        news=0.20,
        macro=0.15,
        fundamentals=0.15,
        risk_penalty=0.20,
    ),
    "20d": FusionWeights(
        technical=0.15,
        news=0.10,
        macro=0.20,
        fundamentals=0.35,
        risk_penalty=0.20,
    ),
}

# Default single-horizon FusionWeights remains the 5d balanced vector for v1 compatibility.
assert FusionWeights() == BALANCED_HORIZON_WEIGHTS["5d"]


def horizon_weights(horizon: Horizon, *, preset: str = "balanced") -> FusionWeights:
    if preset != "balanced":
        raise ValueError(
            f"Unsupported weight preset {preset!r}; only 'balanced' is enabled in MVP"
        )
    try:
        return BALANCED_HORIZON_WEIGHTS[horizon]
    except KeyError as exc:
        raise ValueError(f"Unknown horizon {horizon!r}") from exc
