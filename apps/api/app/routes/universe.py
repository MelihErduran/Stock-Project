from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.portfolio import (
    SectorMetadataResponse,
    UniverseSymbolItem,
    UniverseSymbolsResponse,
)
from app.services.sector_metadata import get_sector_info
from app.services.universe import search_symbols

router = APIRouter(prefix="/v3/universe", tags=["v3-universe"])

CSV_TEMPLATE = (
    "symbol,shares,cost_basis_per_share,acquired_date\n"
    "NVDA,100,450.20,2024-03-15\n"
    "AAPL,50,180.50,\n"
    "SPY,25,510.00,2023-11-02\n"
)


@router.get("/symbols", response_model=UniverseSymbolsResponse)
def get_universe_symbols(
    q: str = Query(default="", max_length=16),
    limit: int = Query(default=20, ge=1, le=100),
    _user: User = Depends(get_current_user),
) -> UniverseSymbolsResponse:
    items = [
        UniverseSymbolItem(symbol=item["symbol"], company_name=item["company_name"])
        for item in search_symbols(q, limit=limit)
    ]
    return UniverseSymbolsResponse(items=items)


@router.get("/sector", response_model=SectorMetadataResponse)
def get_universe_sector(
    symbol: str = Query(min_length=1, max_length=16),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SectorMetadataResponse:
    _ = user
    info = get_sector_info(db, symbol)
    return SectorMetadataResponse(
        symbol=info.symbol,
        company_name=info.company_name,
        sector=info.sector,
        industry=info.industry,
        macro_tag=info.macro_tag,
        source=info.source,
    )


@router.get("/portfolio-template.csv", response_class=PlainTextResponse)
def download_portfolio_template(
    _user: User = Depends(get_current_user),
) -> PlainTextResponse:
    return PlainTextResponse(
        content=CSV_TEMPLATE,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="portfolio-template.csv"'
        },
    )
