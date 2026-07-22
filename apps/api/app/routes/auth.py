from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.models.watchlist import WatchlistItem
from app.schemas.auth import (
    LoginRequest,
    OnboardingRequest,
    SignupRequest,
    UserResponse,
    V3OnboardingRequest,
)
from app.services.auth import (
    SESSION_COOKIE,
    SESSION_DAYS,
    company_name_for_symbol,
    create_session_token,
    hash_password,
    is_admin_email,
    validate_symbol,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, user: User) -> None:
    token = create_session_token(
        user_id=str(user.id), email=user.email, role=user.role
    )
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_DAYS * 24 * 60 * 60,
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE, path="/")


@router.post("/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def signup(
    payload: SignupRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    role = "admin" if is_admin_email(email) else "retail_trader"
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        name=payload.name.strip(),
        role=role,
        plan="admin" if role == "admin" else "free",
        onboarding_completed=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _set_session_cookie(response, user)
    return user


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if is_admin_email(email) and user.role != "admin":
        user.role = "admin"
        user.plan = "admin"
        db.commit()
        db.refresh(user)
    elif is_admin_email(email) and user.plan != "admin":
        user.plan = "admin"
        db.commit()
        db.refresh(user)

    _set_session_cookie(response, user)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    _clear_session_cookie(response)


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.patch("/onboarding", response_model=UserResponse)
def complete_onboarding(
    payload: OnboardingRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    user.role = payload.role if user.role != "admin" else user.role
    user.plan = payload.plan
    user.onboarding_completed = True

    existing_symbols = {
        item.symbol
        for item in db.scalars(
            select(WatchlistItem).where(WatchlistItem.user_id == user.id)
        ).all()
    }

    next_sort = db.scalar(
        select(func.coalesce(func.max(WatchlistItem.sort_order), 0)).where(
            WatchlistItem.user_id == user.id
        )
    ) or 0

    for raw_symbol in payload.tickers:
        try:
            symbol = validate_symbol(raw_symbol)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc
        if symbol in existing_symbols:
            continue
        next_sort += 1
        db.add(
            WatchlistItem(
                user_id=user.id,
                symbol=symbol,
                company_name=company_name_for_symbol(symbol),
                price_change_pct=Decimal("0"),
                sort_order=next_sort,
            )
        )
        existing_symbols.add(symbol)

    if not existing_symbols:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one ticker is required",
        )

    db.commit()
    db.refresh(user)
    return user


@router.patch("/onboarding/v3", response_model=UserResponse)
def complete_v3_onboarding(
    payload: V3OnboardingRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """Mark onboarding complete for portfolio-first v3 flow (no watchlist)."""
    if user.role != "admin":
        user.role = payload.role
    # Normalize legacy plan aliases while accepting v3 plan names.
    from app.services.entitlements import normalize_plan

    user.plan = normalize_plan(payload.plan)
    user.onboarding_completed = True
    db.commit()
    db.refresh(user)
    return user
