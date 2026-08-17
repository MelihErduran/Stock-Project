"""Robinhood / SnapTrade broker linking routes."""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.broker_connection import BrokerConnection
from app.models.broker_lot import BrokerLot
from app.models.portfolio import Portfolio
from app.models.position import Position
from app.models.user import User
from app.schemas.brokers import (
    BrokerConnectionListResponse,
    BrokerConnectionResponse,
    BrokerLotListResponse,
    BrokerLotResponse,
    BrokerSyncAcceptedResponse,
    RobinhoodLinkRequest,
    RobinhoodLinkResponse,
)
from app.services.broker_sync_enqueue import enqueue_broker_sync
from app.services.crypto import encrypt_secret
from app.services.snaptrade import (
    SnapTradeConfigError,
    connection_portal_url,
    delete_user,
    register_user,
)
from app.services.snaptrade_webhooks import position_count_for_portfolio

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v3/brokers", tags=["v3-brokers"])
lots_router = APIRouter(prefix="/v3/portfolios", tags=["v3-brokers"])


def _connection_response(
    db: Session, connection: BrokerConnection
) -> BrokerConnectionResponse:
    return BrokerConnectionResponse(
        id=connection.id,
        provider=connection.provider,
        broker_slug=connection.broker_slug,
        account_name=connection.account_name,
        portfolio_id=connection.portfolio_id,
        status=connection.status,
        last_synced_at=connection.last_synced_at,
        last_sync_error=connection.last_sync_error,
        position_count=position_count_for_portfolio(db, connection.portfolio_id),
        created_at=connection.created_at,
        updated_at=connection.updated_at,
    )


def _get_owned_connection(
    db: Session, *, connection_id: uuid.UUID, user: User
) -> BrokerConnection:
    connection = db.get(BrokerConnection, connection_id)
    if connection is None or connection.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Connection not found"
        )
    return connection


@router.post("/robinhood/link", response_model=RobinhoodLinkResponse)
def link_robinhood(
    body: RobinhoodLinkRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RobinhoodLinkResponse:
    body = body or RobinhoodLinkRequest()
    redirect_uri = (body.redirect_uri or "").strip() or (
        f"{settings.app_base_url.rstrip('/')}/v3/brokers/callback"
    )

    existing = db.scalar(
        select(BrokerConnection)
        .where(
            BrokerConnection.user_id == user.id,
            BrokerConnection.status.in_(("pending", "active", "broken")),
        )
        .order_by(BrokerConnection.created_at.desc())
    )

    try:
        if existing is None:
            registered = register_user(user)
            connection = BrokerConnection(
                user_id=user.id,
                snaptrade_user_id=registered["userId"],
                snaptrade_user_secret_enc=encrypt_secret(registered["userSecret"]),
                status="pending",
            )
            db.add(connection)
            db.commit()
            db.refresh(connection)
        else:
            connection = existing
            if connection.status == "broken" and connection.brokerage_authorization_id:
                portal = connection_portal_url(
                    connection,
                    redirect_uri,
                    reconnect=connection.brokerage_authorization_id,
                )
                return RobinhoodLinkResponse(
                    portal_url=portal, connection_id=connection.id
                )

        portal = connection_portal_url(connection, redirect_uri)
    except SnapTradeConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except Exception as exc:
        logger.exception("robinhood link failed for user=%s", user.id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to start Robinhood linking",
        ) from exc

    return RobinhoodLinkResponse(portal_url=portal, connection_id=connection.id)


@router.get("/connections", response_model=BrokerConnectionListResponse)
def list_connections(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BrokerConnectionListResponse:
    rows = db.scalars(
        select(BrokerConnection)
        .where(
            BrokerConnection.user_id == user.id,
            BrokerConnection.status != "disconnected",
        )
        .order_by(BrokerConnection.created_at.desc())
    ).all()
    return BrokerConnectionListResponse(
        items=[_connection_response(db, row) for row in rows]
    )


@router.post(
    "/connections/{connection_id}/sync",
    response_model=BrokerSyncAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def sync_connection_route(
    connection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BrokerSyncAcceptedResponse:
    connection = _get_owned_connection(db, connection_id=connection_id, user=user)
    if connection.portfolio_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Connection is not fully linked yet",
        )
    # Manual syncs get a unique key so they always queue.
    import uuid as uuid_mod

    key = f"broker_sync:{connection.id}:manual:{uuid_mod.uuid4().hex[:8]}"
    job = enqueue_broker_sync(db, connection=connection, idempotency_key=key)
    return BrokerSyncAcceptedResponse(
        status="accepted",
        job_id=job.id if job else None,
        connection_id=connection.id,
    )


@router.delete("/connections/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_connection(
    connection_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    connection = _get_owned_connection(db, connection_id=connection_id, user=user)
    try:
        delete_user(connection)
    except SnapTradeConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except Exception:
        logger.exception(
            "SnapTrade delete_user failed connection=%s; marking disconnected locally",
            connection.id,
        )
    connection.status = "disconnected"
    connection.snaptrade_user_secret_enc = encrypt_secret(f"revoked:{connection.id}")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@lots_router.get(
    "/{portfolio_id}/positions/{position_id}/lots",
    response_model=BrokerLotListResponse,
)
def list_position_lots(
    portfolio_id: uuid.UUID,
    position_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BrokerLotListResponse:
    portfolio = db.get(Portfolio, portfolio_id)
    if portfolio is None or portfolio.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found"
        )
    position = db.get(Position, position_id)
    if position is None or position.portfolio_id != portfolio.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Position not found"
        )
    lots = db.scalars(
        select(BrokerLot)
        .where(
            BrokerLot.portfolio_id == portfolio.id,
            BrokerLot.symbol == position.symbol,
        )
        .order_by(BrokerLot.trade_date.asc(), BrokerLot.created_at.asc())
    ).all()
    return BrokerLotListResponse(
        items=[BrokerLotResponse.model_validate(lot) for lot in lots]
    )
