import asyncio
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import models as _models  # noqa: F401
from app.core.config import get_settings
from app.db import Base, engine, get_db
from app.routers.agent import router as agent_router
from app.routers.auth import router as auth_router
from app.routers.farmer import router as farmer_router
from app.routers.marketplace import router as marketplace_router
from app.routers.opportunities import router as opportunities_router
from app.routers.sourcing import router as sourcing_router

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0", debug=settings.debug)

# Python Workers currently require serialized synchronous SQLAlchemy access.
_cloudflare_db_lock = asyncio.Lock()


@app.middleware("http")
async def serialize_cloudflare_database_access(request, call_next):
    if settings.environment.lower() in {"production", "prod"} and (
        request.url.path.startswith("/api/") or request.url.path == "/health"
    ):
        async with _cloudflare_db_lock:
            return await call_next(request)
    return await call_next(request)
app.include_router(auth_router)
app.include_router(sourcing_router)
app.include_router(marketplace_router)
app.include_router(farmer_router)
app.include_router(opportunities_router)
app.include_router(agent_router)
DatabaseSession = Annotated[Session, Depends(get_db)]
static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.on_event("startup")
def create_dev_schema():
    if settings.environment == "development":
        Base.metadata.create_all(bind=engine)
        columns = {column["name"] for column in inspect(engine).get_columns("users")}
        if "is_admin" not in columns:
            with engine.begin() as connection:
                connection.execute(
                    text("ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT FALSE")
                )


@app.get("/")
def root():
    return {"name": settings.app_name, "docs": "/docs"}


@app.get("/app", include_in_schema=False)
def sourcing_workspace():
    return FileResponse(static_dir / "index.html")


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
