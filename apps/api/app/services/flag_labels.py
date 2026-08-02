"""Human-readable labels for portfolio metric flag IDs."""

from __future__ import annotations

import re

FLAG_LABELS: dict[str, str] = {
    "concentration_top1": "Top-1 concentration",
    "concentration_top3": "Top-3 concentration",
    "earnings_cluster": "Earnings cluster",
    "macro_fed_sensitive": "Fed-sensitive exposure",
    "macro_fed_sensitive_event_risk": "Fed-sensitive event risk",
    "correlation_mega_cap_tech": "Mega-cap tech correlation",
    "correlation_energy": "Energy correlation",
}

# Longer keys first so macro_fed_sensitive_event_risk wins over macro_fed_sensitive.
_FLAG_TOKEN_RE = re.compile(
    "|".join(
        re.escape(k)
        for k in sorted(FLAG_LABELS.keys(), key=len, reverse=True)
    )
    + r"|sector_[A-Za-z0-9_]+|macro_[A-Za-z0-9_]+|correlation_[A-Za-z0-9_]+|concentration_[A-Za-z0-9_]+"
)


def flag_label(flag: str) -> str:
    key = (flag or "").strip()
    if not key:
        return ""
    if key in FLAG_LABELS:
        return FLAG_LABELS[key]
    if key.startswith("sector_"):
        sector = key[len("sector_") :].replace("_", " ")
        return f"{sector} sector"
    if key.startswith("macro_"):
        return key[len("macro_") :].replace("_", " ")
    if key.startswith("correlation_"):
        return f"{key[len('correlation_') :].replace('_', ' ')} correlation"
    if key.startswith("concentration_"):
        rest = key[len("concentration_") :].replace("_", " ")
        return f"Concentration ({rest})"
    return key.replace("_", " ")


def humanize_flag_text(text: str) -> str:
    """Replace raw flag IDs embedded in prose with display labels."""
    if not text:
        return text

    def _sub(match: re.Match[str]) -> str:
        return flag_label(match.group(0))

    return _FLAG_TOKEN_RE.sub(_sub, text)
