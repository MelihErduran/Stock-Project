from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.portfolio import Portfolio
from app.models.position import Position
from app.models.user import User
from app.schemas.portfolio import (
    BulkPositionsRequest,
    BulkPositionsResponse,
    DigestFailureItem,
    DigestFailuresResponse,
    DigestPreviewResponse,
    PortfolioCreate,
    PortfolioDetailResponse,
    PortfolioSummaryResponse,
    PortfolioUpdate,
    PositionCreate,
    PositionListResponse,
    PositionResponse,
    PositionUpdate,
)
from app.services.bulk_positions import apply_bulk_positions, bulk_inputs_to_parsed
from app.services.csv_positions import parse_positions_csv
from app.services.entitlements import get_entitlements
from app.services.portfolio_evaluator import enqueue_position_change_reeval
from app.services.morning_digest import (
    list_recent_digest_failures,
    preview_morning_digest,
)


router = APIRouter(prefix="/v3/portfolios", tags=["v3-portfolios"])
digest_router = APIRouter(prefix="/v3", tags=["v3-digest"])


def _ensure_portfolio_capacity(db: Session, user: User) -> None:
    ents = get_entitlements(user.plan, role=user.role)
    count = db.scalar(
        select(func.count()).select_from(Portfolio).where(Portfolio.user_id == user.id)
    )
    if int(count or 0) >= ents.max_portfolios:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Plan '{ents.plan}' allows {ents.max_portfolios} portfolio(s); "
                "upgrade to add more."
            ),
        )


def _ensure_position_capacity(
    db: Session, *, portfolio_id: UUID, user: User, adding: int = 1
) -> None:
    ents = get_entitlements(user.plan, role=user.role)
    count = db.scalar(
        select(func.count())
        .select_from(Position)
        .where(Position.portfolio_id == portfolio_id)
    )
    if int(count or 0) + adding > ents.max_positions_per_portfolio:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Plan '{ents.plan}' allows "
                f"{ents.max_positions_per_portfolio} positions per portfolio."
            ),
        )


def _gate_digest(user: User, enabled: bool) -> bool:
    ents = get_entitlements(user.plan, role=user.role)
    if enabled and not ents.email_digest_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email digest requires Personal or Investor plan.",
        )
    return enabled


def _gate_weight_preset(user: User, preset: str) -> str:
    ents = get_entitlements(user.plan, role=user.role)
    normalized = preset.strip().lower()
    if normalized != "balanced" and not ents.weight_presets_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Weight presets other than 'balanced' require Personal or "
                "Investor plan."
            ),
        )
    return normalized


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
    _ensure_portfolio_capacity(db, user)
    digest = _gate_digest(user, payload.email_digest_enabled)
    portfolio = Portfolio(
        user_id=user.id,
        name=payload.name,
        timezone=payload.timezone,
        weight_preset=_gate_weight_preset(user, payload.weight_preset),
        email_digest_enabled=digest,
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
    portfolio.weight_preset = _gate_weight_preset(user, payload.weight_preset)
    portfolio.email_digest_enabled = _gate_digest(user, payload.email_digest_enabled)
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
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    ents = get_entitlements(user.plan, role=user.role)
    if len(portfolio.positions) + 1 > ents.max_positions_per_portfolio:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Plan '{ents.plan}' allows "
                f"{ents.max_positions_per_portfolio} positions per portfolio."
            ),
        )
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
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    enqueue_position_change_reeval(
        db,
        portfolio=portfolio,
        plan=user.plan,
        changed_position_ids={position.id},
    )
    return position


@router.post(
    "/{portfolio_id}/positions/bulk",
    response_model=BulkPositionsResponse,
)
async def bulk_upsert_positions(
    portfolio_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BulkPositionsResponse:
    _get_owned_portfolio(db, portfolio_id=portfolio_id, user_id=user.id)

    content_type = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="CSV file is required",
            )
        raw_bytes = await upload.read()
        try:
            raw = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="CSV must be UTF-8 encoded",
            ) from exc
        try:
            parsed = parse_positions_csv(raw)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc
        bulk_mode = str(form.get("mode") or "merge").strip().lower()
        if bulk_mode not in {"merge", "replace"}:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="mode must be merge or replace",
            )
    else:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Provide a JSON body or a CSV file",
            ) from exc
        payload = BulkPositionsRequest.model_validate(body)
        parsed = bulk_inputs_to_parsed(payload.positions)
        bulk_mode = payload.mode

    ents = get_entitlements(user.plan, role=user.role)
    incoming_symbols = {row.symbol for row in parsed.accepted if row.symbol}
    if bulk_mode == "replace":
        projected = len(incoming_symbols)
    else:
        existing = {
            s
            for s in db.scalars(
                select(Position.symbol).where(Position.portfolio_id == portfolio_id)
            ).all()
        }
        projected = len(existing | incoming_symbols)
    if projected > ents.max_positions_per_portfolio:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Plan '{ents.plan}' allows "
                f"{ents.max_positions_per_portfolio} positions per portfolio "
                f"(would be {projected})."
            ),
        )

    result = apply_bulk_positions(
        db,
        portfolio_id=portfolio_id,
        mode=bulk_mode,
        parsed=parsed,
    )
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    changed_ids = {item.id for item in result.accepted}
    # Replace mode may remove symbols; rebuild metrics even if accepted is empty.
    enqueue_position_change_reeval(
        db,
        portfolio=portfolio,
        plan=user.plan,
        changed_position_ids=changed_ids if changed_ids else None,
    )
    return result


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
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    enqueue_position_change_reeval(
        db,
        portfolio=portfolio,
        plan=user.plan,
        changed_position_ids={position.id},
    )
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
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    # Rebuild snapshot/metrics from prior evals for remaining positions.
    enqueue_position_change_reeval(
        db,
        portfolio=portfolio,
        plan=user.plan,
        changed_position_ids=None,
    )


@router.get(
    "/{portfolio_id}/digest/preview",
    response_model=DigestPreviewResponse,
)
def preview_digest(
    portfolio_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DigestPreviewResponse:
    """Today's would-be morning email (no send)."""
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    content = preview_morning_digest(db, portfolio=portfolio)
    if content is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No completed snapshot available to preview a digest.",
        )
    return DigestPreviewResponse(
        subject=content.subject,
        text_body=content.text_body,
        html_body=content.html_body,
        portfolio_id=content.portfolio_id,
        snapshot_id=content.snapshot_id,
        local_date=content.local_date,
        idempotency_key=content.idempotency_key,
    )


@digest_router.get("/digest-failures", response_model=DigestFailuresResponse)
def digest_failures(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DigestFailuresResponse:
    alerts = list_recent_digest_failures(db, user_id=user.id)
    return DigestFailuresResponse(
        items=[
            DigestFailureItem(
                id=alert.id,
                portfolio_id=alert.portfolio_id,
                subject=alert.subject,
                error_message=alert.error_message,
                attempt_count=int(alert.attempt_count or 0),
                created_at=alert.created_at,
            )
            for alert in alerts
        ]
    )
