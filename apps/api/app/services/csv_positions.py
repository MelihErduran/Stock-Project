from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pydantic import ValidationError

from app.schemas.portfolio import PositionCreate
from app.services.universe import require_known_symbol

CANONICAL_COLUMNS = (
    "symbol",
    "shares",
    "cost_basis_per_share",
    "acquired_date",
)

_CURRENCY_CHARS = re.compile(r"[\$,]")
_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class ParsedPositionRow:
    row: int
    symbol: str | None
    shares: Decimal | None
    cost_basis_per_share: Decimal | None
    acquired_date: date | None
    raw: dict[str, str]


@dataclass(frozen=True)
class RejectedPositionRow:
    row: int
    symbol: str | None
    reason: str


@dataclass
class ParsedBulkPositions:
    accepted: list[PositionCreate]
    rejected: list[RejectedPositionRow]
    warnings: list[str]


def _normalize_header(value: str) -> str:
    return _WHITESPACE.sub("_", value.strip().lower())


def _clean_number(value: str) -> str:
    cleaned = _CURRENCY_CHARS.sub("", value.strip())
    cleaned = cleaned.replace(" ", "")
    if cleaned.endswith("%"):
        cleaned = cleaned[:-1]
    return cleaned


def parse_decimal(value: str, *, field: str) -> Decimal:
    cleaned = _clean_number(value)
    if not cleaned:
        raise ValueError(f"{field} is required")
    try:
        number = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid {field}: {value}") from exc
    return number


def parse_acquired_date(value: str) -> date | None:
    text = value.strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid acquired_date: {value}")


def _row_dict_from_values(values: dict[str, str], row_number: int) -> ParsedPositionRow:
    return ParsedPositionRow(
        row=row_number,
        symbol=values.get("symbol") or None,
        shares=None,
        cost_basis_per_share=None,
        acquired_date=None,
        raw=values,
    )


def _validate_row(row: ParsedPositionRow) -> PositionCreate | RejectedPositionRow:
    symbol_raw = (row.raw.get("symbol") or "").strip()
    shares_raw = (row.raw.get("shares") or "").strip()
    cost_raw = (row.raw.get("cost_basis_per_share") or "").strip()
    acquired_raw = (row.raw.get("acquired_date") or "").strip()

    if not symbol_raw and not shares_raw and not cost_raw and not acquired_raw:
        return RejectedPositionRow(
            row=row.row,
            symbol=None,
            reason="empty row",
        )

    try:
        symbol = require_known_symbol(symbol_raw)
        shares = parse_decimal(shares_raw, field="shares")
        cost = parse_decimal(cost_raw, field="cost_basis_per_share")
        acquired = parse_acquired_date(acquired_raw)
        return PositionCreate(
            symbol=symbol,
            shares=shares,
            cost_basis_per_share=cost,
            acquired_date=acquired,
        )
    except (ValueError, ValidationError) as exc:
        reason = str(exc)
        if isinstance(exc, ValidationError):
            # Prefer the first human-readable error message.
            errors = exc.errors()
            if errors:
                msg = errors[0].get("msg", reason)
                reason = msg.removeprefix("Value error, ").strip()
        return RejectedPositionRow(
            row=row.row,
            symbol=symbol_raw.upper() if symbol_raw else None,
            reason=reason,
        )


def parse_position_rows(
    rows: list[dict[str, str]],
    *,
    start_row: int = 1,
) -> ParsedBulkPositions:
    accepted: list[PositionCreate] = []
    rejected: list[RejectedPositionRow] = []
    seen_symbols: dict[str, int] = {}

    for offset, raw in enumerate(rows):
        row_number = start_row + offset
        parsed = _row_dict_from_values(raw, row_number)
        result = _validate_row(parsed)
        if isinstance(result, RejectedPositionRow):
            if result.reason == "empty row":
                continue
            rejected.append(result)
            continue

        prior_row = seen_symbols.get(result.symbol)
        if prior_row is not None:
            rejected.append(
                RejectedPositionRow(
                    row=row_number,
                    symbol=result.symbol,
                    reason=f"duplicate symbol in upload (first seen on row {prior_row})",
                )
            )
            continue

        seen_symbols[result.symbol] = row_number
        accepted.append(result)

    return ParsedBulkPositions(accepted=accepted, rejected=rejected, warnings=[])


def parse_positions_csv(content: str) -> ParsedBulkPositions:
    if content.startswith("\ufeff"):
        content = content[1:]

    reader = csv.DictReader(io.StringIO(content))
    if reader.fieldnames is None:
        raise ValueError("CSV is missing a header row")

    normalized_headers = [_normalize_header(h) for h in reader.fieldnames if h is not None]
    if not normalized_headers:
        raise ValueError("CSV is missing a header row")

    missing = [col for col in ("symbol", "shares", "cost_basis_per_share") if col not in normalized_headers]
    if missing:
        raise ValueError(f"CSV missing required columns: {', '.join(missing)}")

    ignored = [
        original
        for original, normalized in zip(reader.fieldnames, normalized_headers, strict=True)
        if normalized not in CANONICAL_COLUMNS and original and original.strip()
    ]
    warnings: list[str] = []
    if ignored:
        warnings.append(f"Ignored extra columns: {', '.join(ignored)}")

    header_map = {
        original: normalized
        for original, normalized in zip(reader.fieldnames, normalized_headers, strict=True)
        if original is not None
    }

    rows: list[dict[str, str]] = []
    for raw_row in reader:
        mapped: dict[str, str] = {col: "" for col in CANONICAL_COLUMNS}
        for original, value in raw_row.items():
            if original is None:
                continue
            key = header_map.get(original)
            if key in CANONICAL_COLUMNS:
                mapped[key] = "" if value is None else str(value)
        rows.append(mapped)

    parsed = parse_position_rows(rows, start_row=2)
    parsed.warnings = warnings
    return parsed
