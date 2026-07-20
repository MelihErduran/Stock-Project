from fastapi import APIRouter

from app.services.demo_portfolio import load_demo_portfolio

router = APIRouter(prefix="/v3", tags=["v3-demo"])


@router.get("/demo")
def get_demo_portfolio() -> dict:
    """Public baked demo — no auth, no live providers."""
    return load_demo_portfolio()
