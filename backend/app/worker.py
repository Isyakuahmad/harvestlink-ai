"""Cloudflare Python Worker entrypoint for the HarvestLink FastAPI application.

This deployment path is experimental until validated with a real Cloudflare account,
Hyperdrive binding, and the current Python Workers runtime.
"""

import asyncio

from starlette.middleware.base import BaseHTTPMiddleware
from workers import WorkerEntrypoint, asgi

from app.cloudflare import configure_worker_environment

_database_request_lock = asyncio.Lock()
_application = None


class SerializedDatabaseMiddleware(BaseHTTPMiddleware):
    """Serialize requests that use synchronous SQLAlchemy with Hyperdrive."""

    async def dispatch(self, request, call_next):
        async with _database_request_lock:
            return await call_next(request)


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        global _application

        configure_worker_environment(self.env)

        if _application is None:
            from app.main import app

            app.add_middleware(SerializedDatabaseMiddleware)
            _application = app

        return await asgi.fetch(_application, request, self.env)
