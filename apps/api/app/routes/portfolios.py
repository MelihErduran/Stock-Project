from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.portfolio import Portfolio
from app.models.position import Position
from app.models.user import User
from app.schemas.portfolio import (
    PortfolioCreate,
    PortfolioDetailResponse,
    PortfolioSummaryResponse,
    PortfolioUpdate,
    PositionCreate,
    PositionListResponse,
    PositionResponse,
    PositionUpdate,
)

router = APIRouter(prefix="/v3/portfolios", tags=["v3-portfolios"])


def _get_owned_portfolio(
    db: Session,
    *,
    portfolio_id: UUID,
    user_id: UUID,
    with_positions: bool = False,
) -> Portfolio:
    stmt = select(Portfolio).where(
        Portfolio.id == portfolio_id,
        Portfolio.user_id == user_id,
    )
    if with_positions:
        stmt = stmt.options(selectinload(Portfolio.positions))
    portfolio = db.scalar(stmt)
    if portfolio is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return portfolio


def _get_owned_position(
    db: Session,
    *,
    portfolio_id: UUID,
    position_id: UUID,
    user_id: UUID,
) -> Position:
    position = db.scalar(
        select(Position)
        .join(Portfolio, Position.portfolio_id == Portfolio.id)
        .where(
            Position.id == position_id,
            Position.portfolio_id == portfolio_id,
            Portfolio.user_id == user_id,
        )
    )
    if position is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return position


def _portfolio_summary(
    portfolio: Portfolio, position_count: int
) -> PortfolioSummaryResponse:
    return PortfolioSummaryResponse(
        id=portfolio.id,
        name=portfolio.name,
        timezone=portfolio.timezone,
        weight_preset=portfolio.weight_preset,
        email_digest_enabled=portfolio.email_digest_enabled,
        email_digest_hour=portfolio.email_digest_hour,
        position_count=position_count,
        created_at=portfolio.created_at,
        updated_at=portfolio.updated_at,
    )


def _portfolio_detail(portfolio: Portfolio) -> PortfolioDetailResponse:
    return PortfolioDetailResponse(
        id=portfolio.id,
        name=portfolio.name,
        timezone=portfolio.timezone,
        weight_preset=portfolio.weight_preset,
        email_digest_enabled=portfolio.email_digest_enabled,
        email_digest_hour=portfolio.email_digest_hour,
        positions=[PositionResponse.model_validate(p) for p in portfolio.positions],
        created_at=portfolio.created_at,
        updated_at=portfolio.updated_at,
    )


def _is_unique_violation(exc: IntegrityError, constraint_name: str) -> bool:
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    if diag is not None and getattr(diag, "constraint_name", None) == constraint_name:
        return True
    return constraint_name in str(orig)


@router.post(
    "",
    response_model=PortfolioDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_portfolio(
    payload: PortfolioCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PortfolioDetailResponse:
    portfolio = Portfolio(
        user_id=user.id,
        name=payload.name,
        timezone=payload.timezone,
        weight_preset=payload.weight_preset,
        email_digest_enabled=payload.email_digest_enabled,
        email_digest_hour=payload.email_digest_hour,
    )
    db.add(portfolio)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_unique_violation(exc, "uq_portfolios_user_id_name"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Portfolio name already exists",
            ) from exc
        raise
    db.refresh(portfolio)
    return _portfolio_detail(portfolio)


@router.get("", response_model=list[PortfolioSummaryResponse])
def list_portfolios(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PortfolioSummaryResponse]:
    rows = db.execute(
        select(Portfolio, func.count(Position.id))
        .outerjoin(Position, Position.portfolio_id == Portfolio.id)
        .where(Portfolio.user_id == user.id)
        .group_by(Portfolio.id)
        .order_by(Portfolio.created_at.asc(), Portfolio.name.asc())
    ).all()
    return [_portfolio_summary(portfolio, count) for portfolio, count in rows]


@router.get("/{portfolio_id}", response_model=PortfolioDetailResponse)
def get_portfolio(
    portfolio_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PortfolioDetailResponse:
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    return _portfolio_detail(portfolio)


@router.put("/{portfolio_id}", response_model=PortfolioDetailResponse)
def update_portfolio(
    portfolio_id: UUID,
    payload: PortfolioUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PortfolioDetailResponse:
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    portfolio.name = payload.name
    portfolio.timezone = payload.timezone
    portfolio.weight_preset = payload.weight_preset
    portfolio.email_digest_enabled = payload.email_digest_enabled
    portfolio.email_digest_hour = payload.email_digest_hour
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_unique_violation(exc, "uq_portfolios_user_id_name"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Portfolio name already exists",
            ) from exc
        raise
    db.refresh(portfolio)
    return _portfolio_detail(portfolio)


@router.delete("/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_portfolio(
    portfolio_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    portfolio = _get_owned_portfolio(db, portfolio_id=portfolio_id, user_id=user.id)
    db.delete(portfolio)
    db.commit()


@router.post(
    "/{portfolio_id}/positions",
    response_model=PositionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_position(
    portfolio_id: UUID,
    payload: PositionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Position:
    _get_owned_portfolio(db, portfolio_id=portfolio_id, user_id=user.id)
    position = Position(
        portfolio_id=portfolio_id,
        symbol=payload.symbol,
        shares=payload.shares,
        cost_basis_per_share=payload.cost_basis_per_share,
        acquired_date=payload.acquired_date,
    )
    db.add(position)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_unique_violation(exc, "uq_positions_portfolio_id_symbol"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Symbol already exists in portfolio",
            ) from exc
        raise
    db.refresh(position)
    return position


@router.get(
    "/{portfolio_id}/positions",
    response_model=PositionListResponse,
)
def list_positions(
    portfolio_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PositionListResponse:
    _get_owned_portfolio(db, portfolio_id=portfolio_id, user_id=user.id)
    positions = db.scalars(
        select(Position)
        .where(Position.portfolio_id == portfolio_id)
        .order_by(Position.symbol.asc())
    ).all()
    return PositionListResponse(
        items=[PositionResponse.model_validate(p) for p in positions]
    )


@router.put(
    "/{portfolio_id}/positions/{position_id}",
    response_model=PositionResponse,
)
def update_position(
    portfolio_id: UUID,
    position_id: UUID,
    payload: PositionUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Position:
    position = _get_owned_position(
        db,
        portfolio_id=portfolio_id,
        position_id=position_id,
        user_id=user.id,
    )
    position.symbol = payload.symbol
    position.shares = payload.shares
    position.cost_basis_per_share = payload.cost_basis_per_share
    position.acquired_date = payload.acquired_date
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if _is_unique_violation(exc, "uq_positions_portfolio_id_symbol"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Symbol already exists in portfolio",
            ) from exc
        raise
    db.refresh(position)
    return position


@router.delete(
    "/{portfolio_id}/positions/{position_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_position(
    portfolio_id: UUID,
    position_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    position = _get_owned_position(
        db,
        portfolio_id=portfolio_id,
        position_id=position_id,
        user_id=user.id,
    )
    db.delete(position)
    db.commit()
