from dataclasses import dataclass
from typing import Literal

Horizon = Literal["1d", "5d", "20d"]
WeightPreset = Literal["balanced", "aggressive", "conservative"]


@dataclass(frozen=True)
class FusionWeights:
    technical: float = 0.30
    news: float = 0.20
    macro: float = 0.15
    fundamentals: float = 0.15
    risk_penalty: float = 0.20


# Spec §9.3 balanced defaults.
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

# Aggressive: tilt toward tape + news; lower fundamentals/macro.
AGGRESSIVE_HORIZON_WEIGHTS: dict[Horizon, FusionWeights] = {
    "1d": FusionWeights(
        technical=0.50,
        news=0.30,
        macro=0.10,
        fundamentals=0.02,
        risk_penalty=0.15,
    ),
    "5d": FusionWeights(
        technical=0.40,
        news=0.25,
        macro=0.12,
        fundamentals=0.08,
        risk_penalty=0.15,
    ),
    "20d": FusionWeights(
        technical=0.25,
        news=0.20,
        macro=0.15,
        fundamentals=0.25,
        risk_penalty=0.15,
    ),
}

# Conservative: tilt toward fundamentals/macro and heavier risk penalty.
CONSERVATIVE_HORIZON_WEIGHTS: dict[Horizon, FusionWeights] = {
    "1d": FusionWeights(
        technical=0.35,
        news=0.20,
        macro=0.20,
        fundamentals=0.10,
        risk_penalty=0.25,
    ),
    "5d": FusionWeights(
        technical=0.20,
        news=0.15,
        macro=0.20,
        fundamentals=0.20,
        risk_penalty=0.25,
    ),
    "20d": FusionWeights(
        technical=0.10,
        news=0.05,
        macro=0.25,
        fundamentals=0.40,
        risk_penalty=0.25,
    ),
}

PRESET_HORIZON_WEIGHTS: dict[WeightPreset, dict[Horizon, FusionWeights]] = {
    "balanced": BALANCED_HORIZON_WEIGHTS,
    "aggressive": AGGRESSIVE_HORIZON_WEIGHTS,
    "conservative": CONSERVATIVE_HORIZON_WEIGHTS,
}

# Default single-horizon FusionWeights remains the 5d balanced vector for v1 compatibility.
assert FusionWeights() == BALANCED_HORIZON_WEIGHTS["5d"]


def normalize_weight_preset(preset: str | None) -> WeightPreset:
    value = (preset or "balanced").strip().lower()
    if value not in PRESET_HORIZON_WEIGHTS:
        raise ValueError(
            f"Unsupported weight preset {preset!r}; "
            f"allowed: {', '.join(sorted(PRESET_HORIZON_WEIGHTS))}"
        )
    return value  # type: ignore[return-value]


def weights_for_preset(preset: str | None = "balanced") -> dict[Horizon, FusionWeights]:
    return PRESET_HORIZON_WEIGHTS[normalize_weight_preset(preset)]


def horizon_weights(horizon: Horizon, *, preset: str = "balanced") -> FusionWeights:
    try:
        return weights_for_preset(preset)[horizon]
    except KeyError as exc:
        raise ValueError(f"Unknown horizon {horizon!r}") from exc
