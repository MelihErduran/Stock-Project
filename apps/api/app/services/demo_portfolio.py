"""Public demo portfolio — fixed eight-ticker baked snapshot (no live providers)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DEMO_DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "demo_portfolio.json"


@lru_cache(maxsize=1)
def load_demo_portfolio() -> dict[str, Any]:
    return json.loads(DEMO_DATA_PATH.read_text(encoding="utf-8"))
