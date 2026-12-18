import time
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, Request

from parcelo.api import auth, debug, reports, shipments, tracking, webhooks
from parcelo.config import get_settings
from parcelo.services.reconcile import reconcile_lost_parcels

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = BackgroundScheduler(timezone="UTC")
    scheduler.add_job(reconcile_lost_parcels, "cron", hour=2, minute=30, id="reconcile-lost")
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Parcelo", version="2.3.0", lifespan=lifespan)

    @app.middleware("http")
    async def timing(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Response-Ms"] = f"{(time.perf_counter() - started) * 1000:.1f}"
        return response

    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(shipments.router, prefix=API_PREFIX)
    app.include_router(reports.router, prefix=API_PREFIX)
    app.include_router(tracking.router)
    app.include_router(webhooks.router)
    if settings.enable_debug_routes:
        app.include_router(debug.router)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


app = create_app()
