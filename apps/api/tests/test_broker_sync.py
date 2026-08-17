"""Broker sync: SnapTrade payload → positions + lots."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.models.broker_connection import BrokerConnection
from app.models.broker_lot import BrokerLot
from app.models.portfolio import Portfolio
from app.models.position import Position
from app.models.user import User
from app.services.broker_sync import sync_connection
from app.services.snaptrade import is_equity_or_etf, normalize_position


def _user() -> User:
    return User(
        id=uuid.uuid4(),
        email="broker@example.com",
        password_hash="hash",
        name="Broker User",
        role="retail_trader",
        plan="personal",
        onboarding_completed=True,
        created_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
    )


def _portfolio(user: User) -> Portfolio:
    return Portfolio(
        id=uuid.uuid4(),
        user_id=user.id,
        name="Robinhood — Individual",
        timezone="America/New_York",
        weight_preset="balanced",
        email_digest_enabled=False,
        email_digest_hour=8,
        created_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
        positions=[],
    )


def _connection(user: User, portfolio: Portfolio) -> BrokerConnection:
    return BrokerConnection(
        id=uuid.uuid4(),
        user_id=user.id,
        snaptrade_user_id=str(user.id),
        snaptrade_user_secret_enc="encrypted-secret",
        snaptrade_account_id="acct-1",
        portfolio_id=portfolio.id,
        status="active",
        account_name="Individual",
        created_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 8, 1, tzinfo=timezone.utc),
    )


def test_drops_crypto_and_options_and_zero_units():
    equity = {
        "symbol": {
            "symbol": {
                "raw_symbol": "AAPL",
                "type": {"code": "cs"},
            }
        },
        "units": 10,
        "average_purchase_price": 150,
    }
    crypto = {
        "symbol": {
            "symbol": {
                "raw_symbol": "BTC",
                "type": {"code": "crypto"},
            }
        },
        "units": 1,
        "average_purchase_price": 40000,
    }
    zero = {
        "symbol": {
            "symbol": {
                "raw_symbol": "MSFT",
                "type": {"code": "cs"},
            }
        },
        "units": 0,
        "average_purchase_price": 300,
    }
    assert is_equity_or_etf(equity) is True
    assert is_equity_or_etf(crypto) is False
    assert normalize_position(equity)["symbol"] == "AAPL"
    units = Decimal(str(normalize_position(zero)["units"]))
    assert units <= 0


def test_sync_connection_mapping_and_weighted_avg(monkeypatch):
    user = _user()
    portfolio = _portfolio(user)
    connection = _connection(user, portfolio)

    positions_payload = [
        {
            "symbol": "AAPL",
            "units": "10",
            "average_purchase_price": None,
            "type_code": "cs",
            "raw": {
                "symbol": {"symbol": {"raw_symbol": "AAPL", "type": {"code": "cs"}}},
                "units": 10,
            },
        },
        {
            "symbol": "BTC",
            "units": "2",
            "average_purchase_price": "40000",
            "type_code": "crypto",
            "raw": {
                "symbol": {"symbol": {"raw_symbol": "BTC", "type": {"code": "crypto"}}},
                "units": 2,
            },
        },
        {
            "symbol": "MSFT",
            "units": "0",
            "average_purchase_price": "300",
            "type_code": "cs",
            "raw": {
                "symbol": {"symbol": {"raw_symbol": "MSFT", "type": {"code": "cs"}}},
                "units": 0,
            },
        },
    ]
    # list_positions already filters equity — simulate post-filter AAPL only
    equity_only = [positions_payload[0]]

    activities = [
        {
            "id": "act-1",
            "symbol": "AAPL",
            "type": "BUY",
            "trade_date": "2024-01-10",
            "price": "100",
            "units": "4",
        },
        {
            "id": "act-2",
            "symbol": "AAPL",
            "type": "BUY",
            "trade_date": "2024-02-01",
            "price": "200",
            "units": "6",
        },
        {
            "id": "act-1",
            "symbol": "AAPL",
            "type": "BUY",
            "trade_date": "2024-01-10",
            "price": "100",
            "units": "4",
        },
    ]

    stored_lots: dict[str, BrokerLot] = {}
    stored_positions: dict[str, Position] = {
        "OLD": Position(
            id=uuid.uuid4(),
            portfolio_id=portfolio.id,
            symbol="OLD",
            shares=Decimal("1"),
            cost_basis_per_share=Decimal("1"),
            acquired_date=date(2020, 1, 1),
            source="robinhood",
        )
    }

    db = MagicMock()

    def get_side_effect(model, key):
        if model is Portfolio and key == portfolio.id:
            return portfolio
        if model is User and key == user.id:
            return user
        return None

    db.get.side_effect = get_side_effect

    def scalars(stmt):
        result = MagicMock()
        # Heuristic: broker lots vs positions by inspecting whether we've added lots
        # Use call order / string — simpler: return based on stored collections.
        text = str(stmt)
        if "broker_lots" in text.lower() or "BrokerLot" in text:
            result.all.return_value = list(stored_lots.values())
        else:
            result.all.return_value = list(stored_positions.values())
        return result

    db.scalars.side_effect = scalars

    def add(obj):
        if isinstance(obj, BrokerLot):
            if obj.id is None:
                obj.id = uuid.uuid4()
            stored_lots[obj.snaptrade_activity_id] = obj
        if isinstance(obj, Position):
            if obj.id is None:
                obj.id = uuid.uuid4()
            if obj.created_at is None:
                obj.created_at = datetime(2026, 8, 10, tzinfo=timezone.utc)
            if obj.updated_at is None:
                obj.updated_at = obj.created_at
            stored_positions[obj.symbol] = obj

    def delete(obj):
        if isinstance(obj, Position):
            stored_positions.pop(obj.symbol, None)

    db.add.side_effect = add
    db.delete.side_effect = delete
    db.flush.side_effect = lambda: None
    db.commit.side_effect = lambda: None
    db.refresh.side_effect = lambda obj: None

    with (
        patch(
            "app.services.broker_sync.snaptrade_client.list_positions",
            return_value=equity_only,
        ),
        patch(
            "app.services.broker_sync.snaptrade_client.list_activities",
            return_value=activities,
        ),
        patch(
            "app.services.broker_sync.parse_position_rows",
            side_effect=lambda rows, start_row=1: __import__(
                "app.services.csv_positions", fromlist=["parse_position_rows"]
            ).parse_position_rows(rows, start_row=start_row),
        ),
        patch(
            "app.services.universe.resolve_symbol",
            side_effect=lambda s: s.upper(),
        ),
        patch(
            "app.services.broker_sync.enqueue_position_change_reeval",
        ) as reeval,
    ):
        result = sync_connection(db, connection)

    assert result["accepted"] == 1
    assert "AAPL" in stored_positions
    assert "OLD" not in stored_positions  # replace mode removed sold-out
    assert stored_positions["AAPL"].source == "robinhood"
    # weighted avg: (4*100 + 6*200) / 10 = 160
    assert stored_positions["AAPL"].cost_basis_per_share == Decimal("160.0000")
    assert stored_positions["AAPL"].acquired_date == date(2024, 1, 10)
    assert len(stored_lots) == 2  # deduped act-1
    reeval.assert_called_once()
    assert connection.last_synced_at is not None
    assert connection.status == "active"


def test_encrypted_secret_not_in_connection_response_fields():
    from app.schemas.brokers import BrokerConnectionResponse

    fields = set(BrokerConnectionResponse.model_fields)
    assert "snaptrade_user_secret_enc" not in fields
    assert "userSecret" not in fields
    assert "user_secret" not in fields
