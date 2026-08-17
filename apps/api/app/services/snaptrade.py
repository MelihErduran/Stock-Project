"""Thin SnapTrade SDK wrapper — one function per operation for a mockable seam."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

from snaptrade_client import SnapTrade, SnapTradeAuth

from app.config import settings
from app.models.broker_connection import BrokerConnection
from app.models.user import User
from app.services.crypto import decrypt_secret

logger = logging.getLogger(__name__)

EQUITY_ETF_TYPE_CODES = frozenset(
    {
        "cs",  # common stock
        "ps",  # preferred stock
        "et",  # ETF
        "ad",  # ADR
        "equity",
        "etf",
        "stock",
    }
)
CRYPTO_TYPE_CODES = frozenset({"crypto", "cryptocurrency", "ci"})


class SnapTradeConfigError(RuntimeError):
    """Raised when SnapTrade credentials are missing."""


def _client() -> SnapTrade:
    client_id = (settings.snaptrade_client_id or "").strip()
    consumer_key = (settings.snaptrade_consumer_key or "").strip()
    if not client_id or not consumer_key:
        raise SnapTradeConfigError(
            "SNAPTRADE_CLIENT_ID and SNAPTRADE_CONSUMER_KEY must be configured"
        )
    return SnapTrade(
        auth=SnapTradeAuth.commercial_api_key(
            client_id=client_id,
            consumer_key=consumer_key,
        )
    )


def _body(response: Any) -> Any:
    if response is None:
        return None
    body = getattr(response, "body", response)
    if hasattr(body, "to_dict"):
        return body.to_dict()
    return body


def _as_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        result = value.to_dict()
        return result if isinstance(result, dict) else {}
    return {}


def _nested_symbol(payload: dict[str, Any]) -> dict[str, Any]:
    symbol_obj = _as_dict(payload.get("symbol"))
    inner = _as_dict(symbol_obj.get("symbol"))
    return inner or symbol_obj


def _symbol_ticker(payload: dict[str, Any]) -> str | None:
    nested = _nested_symbol(payload)
    ticker = (
        nested.get("raw_symbol")
        or nested.get("symbol")
        or payload.get("symbol")
    )
    if isinstance(ticker, dict):
        ticker = ticker.get("raw_symbol") or ticker.get("symbol")
    if ticker is None:
        return None
    text = str(ticker).strip().upper()
    return text or None


def _symbol_type_code(payload: dict[str, Any]) -> str:
    nested = _nested_symbol(payload)
    type_obj = _as_dict(nested.get("type"))
    code = type_obj.get("code") or type_obj.get("description") or ""
    return str(code).strip().lower()


def is_equity_or_etf(payload: dict[str, Any]) -> bool:
    code = _symbol_type_code(payload)
    if not code:
        # Unknown type: keep if it looks like an equity ticker (no colon crypto pairs).
        ticker = _symbol_ticker(payload) or ""
        return bool(ticker) and ":" not in ticker and "-" not in ticker[-4:]
    if code in CRYPTO_TYPE_CODES:
        return False
    if "option" in code:
        return False
    return code in EQUITY_ETF_TYPE_CODES or code.startswith("cs") or code.startswith("et")


def normalize_position(raw: Any) -> dict[str, Any] | None:
    payload = _as_dict(raw)
    ticker = _symbol_ticker(payload)
    if not ticker:
        return None
    units = payload.get("units")
    if units is None:
        units = payload.get("quantity")
    avg = payload.get("average_purchase_price")
    if avg is None:
        avg = payload.get("averagePurchasePrice")
    return {
        "symbol": ticker,
        "units": units,
        "average_purchase_price": avg,
        "type_code": _symbol_type_code(payload),
        "raw": payload,
    }


def normalize_activity(raw: Any) -> dict[str, Any] | None:
    payload = _as_dict(raw)
    activity_id = payload.get("id") or payload.get("activity_id")
    if activity_id is None:
        return None
    ticker = _symbol_ticker(payload)
    activity_type = str(payload.get("type") or "").strip().upper()
    trade_date = payload.get("trade_date") or payload.get("tradeDate")
    if hasattr(trade_date, "date"):
        trade_date = trade_date.date()
    elif isinstance(trade_date, str) and "T" in trade_date:
        trade_date = trade_date.split("T", 1)[0]
    return {
        "id": str(activity_id),
        "symbol": ticker,
        "type": activity_type,
        "trade_date": trade_date,
        "price": payload.get("price"),
        "units": payload.get("units") or payload.get("amount"),
        "raw": payload,
    }


def register_user(user: User) -> dict[str, str]:
    """Register a SnapTrade user; returns {userId, userSecret} (plaintext secret)."""
    user_id = str(user.id)
    response = _client().authentication.register_snap_trade_user(user_id=user_id)
    body = _as_dict(_body(response))
    secret = body.get("userSecret") or body.get("user_secret")
    if not secret:
        raise RuntimeError("SnapTrade registerUser did not return userSecret")
    return {"userId": str(body.get("userId") or user_id), "userSecret": str(secret)}


def connection_portal_url(
    connection: BrokerConnection,
    redirect_uri: str,
    *,
    reconnect: str | None = None,
) -> str:
    secret = decrypt_secret(connection.snaptrade_user_secret_enc)
    response = _client().authentication.login_snap_trade_user(
        user_id=connection.snaptrade_user_id,
        user_secret=secret,
        broker="ROBINHOOD",
        connection_type="read",
        custom_redirect=redirect_uri,
        connection_portal_version="v4",
        immediate_redirect=True,
        reconnect=reconnect,
    )
    body = _body(response)
    if isinstance(body, str):
        return body
    payload = _as_dict(body)
    url = payload.get("redirectURI") or payload.get("redirect_uri") or payload.get("url")
    if not url:
        raise RuntimeError("SnapTrade login did not return a portal URL")
    return str(url)


def list_accounts(connection: BrokerConnection) -> list[dict[str, Any]]:
    secret = decrypt_secret(connection.snaptrade_user_secret_enc)
    response = _client().account_information.list_user_accounts(
        user_id=connection.snaptrade_user_id,
        user_secret=secret,
    )
    body = _body(response)
    if isinstance(body, list):
        rows = body
    else:
        payload = _as_dict(body)
        rows = payload.get("data") or payload.get("accounts") or []
        if not rows and payload:
            rows = [payload]
    return [_as_dict(row) for row in rows]


def list_positions(
    connection: BrokerConnection, account_id: str
) -> list[dict[str, Any]]:
    secret = decrypt_secret(connection.snaptrade_user_secret_enc)
    response = _client().account_information.get_all_account_positions(
        account_id=account_id,
        user_id=connection.snaptrade_user_id,
        user_secret=secret,
    )
    body = _body(response)
    payload = _as_dict(body) if not isinstance(body, list) else {}
    # Unified endpoint may nest equity vs options; never read option_positions.
    if isinstance(body, list):
        raw_rows = body
    else:
        raw_rows = (
            payload.get("positions")
            or payload.get("data")
            or payload.get("equity_positions")
            or []
        )
    normalized: list[dict[str, Any]] = []
    for row in raw_rows:
        item = normalize_position(row)
        if item is None:
            continue
        if not is_equity_or_etf(item["raw"]):
            continue
        normalized.append(item)
    return normalized


def list_activities(
    connection: BrokerConnection,
    account_id: str,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[dict[str, Any]]:
    secret = decrypt_secret(connection.snaptrade_user_secret_enc)
    response = _client().account_information.get_account_activities(
        account_id=account_id,
        user_id=connection.snaptrade_user_id,
        user_secret=secret,
        start_date=start_date,
        end_date=end_date,
        type="BUY",
    )
    body = _body(response)
    if isinstance(body, list):
        rows = body
    else:
        payload = _as_dict(body)
        rows = payload.get("data") or payload.get("activities") or []
    normalized: list[dict[str, Any]] = []
    for row in rows:
        item = normalize_activity(row)
        if item is None:
            continue
        if item["type"] and item["type"] != "BUY":
            continue
        normalized.append(item)
    return normalized


def delete_user(connection: BrokerConnection) -> None:
    _client().authentication.delete_snap_trade_user(
        user_id=connection.snaptrade_user_id,
    )
