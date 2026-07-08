from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.models.watchlist import WatchlistItem
from app.schemas.watchlist import WatchlistItemResponse, WatchlistResponse
from app.services.auth import company_name_for_symbol, validate_symbol

router = APIRouter()


class WatchlistCreateRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=16)


@router.get("/watchlists", response_model=WatchlistResponse)
def get_watchlists(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WatchlistResponse:
    items = db.scalars(
        select(WatchlistItem)
        .where(WatchlistItem.user_id == user.id)
        .order_by(WatchlistItem.sort_order)
    ).all()
    return WatchlistResponse(
        items=[WatchlistItemResponse.model_validate(item) for item in items]
    )


@router.post(
    "/watchlists",
    response_model=WatchlistItemResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_watchlist_item(
    payload: WatchlistCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WatchlistItem:
    try:
        symbol = validate_symbol(payload.symbol)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    existing = db.scalar(
        select(WatchlistItem).where(
            WatchlistItem.user_id == user.id,
            WatchlistItem.symbol == symbol,
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Symbol already on watchlist",
        )

    next_sort = db.scalar(
        select(func.coalesce(func.max(WatchlistItem.sort_order), 0)).where(
            WatchlistItem.user_id == user.id
        )
    ) or 0

    item = WatchlistItem(
        user_id=user.id,
        symbol=symbol,
        company_name=company_name_for_symbol(symbol),
        price_change_pct=Decimal("0"),
        sort_order=next_sort + 1,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/watchlists/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_watchlist_item(
    item_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    item = db.scalar(
        select(WatchlistItem).where(
            WatchlistItem.id == item_id,
            WatchlistItem.user_id == user.id,
        )
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    db.delete(item)
    db.commit()
