from contextlib import asynccontextmanager
from pathlib import Path
from threading import Event, Thread
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import get_db
from app.routers.admin import router as admin_router
from app.routers.aggregator_transactions import router as aggregator_transactions_router
from app.routers.auth import router as auth_router
from app.routers.farm_records import router as farm_records_router
from app.routers.market_intelligence import router as market_intelligence_router
from app.routers.procurement import router as procurement_router
from app.routers.supply_chain import router as supply_chain_router
from app.routers.whatsapp_farmer import router as whatsapp_farmer_router
from app.routers.workflows import router as workflows_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    worker_thread = None
    stop_event = None
    if settings.workflow_worker_enabled:
        from app.workflow_execution import run_forever

        stop_event = Event()
        worker_thread = Thread(
            target=run_forever,
            kwargs={"stop_event": stop_event},
            name="harvestlink-workflow-worker",
            daemon=True,
        )
        worker_thread.start()
    try:
        yield
    finally:
        if stop_event is not None:
            stop_event.set()
        if worker_thread is not None:
            worker_thread.join(timeout=5)


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    debug=settings.debug,
    lifespan=lifespan,
)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(workflows_router)
app.include_router(procurement_router)
app.include_router(supply_chain_router)
app.include_router(aggregator_transactions_router)
app.include_router(market_intelligence_router)
app.include_router(farm_records_router)
app.include_router(whatsapp_farmer_router)
DatabaseSession = Annotated[Session, Depends(get_db)]


@app.get("/")
def root():
    return {"name": settings.app_name, "docs": "/docs"}


@app.get("/health")
def health(db: DatabaseSession):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail={"status": "degraded", "database": "unavailable"},
        ) from None
    return {"status": "ok", "database": "ok"}


@app.get("/dashboard", include_in_schema=False)
def dashboard():
    return FileResponse(Path(__file__).parent / "static" / "dashboard.html")
