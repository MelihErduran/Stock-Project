from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.watchlist import WatchlistItem
from app.schemas.watchlist import WatchlistItemResponse, WatchlistResponse

router = APIRouter()


@router.get("/watchlist", response_model=WatchlistResponse)
def get_watchlist(db: Session = Depends(get_db)) -> WatchlistResponse:
    items = db.scalars(
        select(WatchlistItem).order_by(WatchlistItem.sort_order)
    ).all()
    return WatchlistResponse(
        items=[WatchlistItemResponse.model_validate(item) for item in items]
    )
