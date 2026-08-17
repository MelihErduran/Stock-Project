from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes.admin import router as admin_router
from app.routes.auth import router as auth_router
from app.routes.billing import router as billing_router
from app.routes.cron import router as cron_router
from app.routes.brokers import lots_router as broker_lots_router
from app.routes.brokers import router as brokers_router
from app.routes.demo import router as demo_router
from app.routes.entitlements import router as entitlements_router
from app.routes.health import router as health_router
from app.routes.paper_trades import router as paper_trades_router
from app.routes.portfolios import digest_router
from app.routes.portfolios import router as portfolios_router
from app.routes.signals import router as signals_router
from app.routes.snapshots import router as snapshots_router
from app.routes.universe import router as universe_router
from app.routes.watchlist import router as watchlist_router
from app.routes.webhooks import router as webhooks_router


app = FastAPI(title="SignalOS API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(cron_router)
app.include_router(auth_router)
app.include_router(watchlist_router)
app.include_router(signals_router)
app.include_router(paper_trades_router)
app.include_router(webhooks_router)
app.include_router(billing_router)
app.include_router(admin_router)
app.include_router(portfolios_router)
app.include_router(digest_router)
app.include_router(demo_router)
app.include_router(entitlements_router)
app.include_router(universe_router)
app.include_router(snapshots_router)
app.include_router(brokers_router)
app.include_router(broker_lots_router)
