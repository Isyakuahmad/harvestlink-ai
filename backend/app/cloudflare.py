"""Configuration helpers shared by the Cloudflare Python Worker and unit tests."""

import os
from urllib.parse import quote_plus


def build_hyperdrive_database_url(hyperdrive: object) -> str:
    """Build the SQLAlchemy URL from Cloudflare's documented Hyperdrive fields."""
    username = quote_plus(str(hyperdrive.user))
    password = quote_plus(str(hyperdrive.password))
    host = str(hyperdrive.host)
    port = int(hyperdrive.port)
    database = quote_plus(str(hyperdrive.database))
    return f"postgresql+pg8000://{username}:{password}@{host}:{port}/{database}"


def configure_worker_environment(env: object) -> str:
    """Map Worker bindings to the settings consumed by the current FastAPI app."""
    os.environ["ENVIRONMENT"] = "production"
    os.environ["SECRET_KEY"] = str(env.SECRET_KEY)
    os.environ["DATABASE_URL"] = build_hyperdrive_database_url(env.HYPERDRIVE)

    for binding, setting in (
        ("AI_API_KEY", "AI_API_KEY"),
        ("AI_BASE_URL", "AI_BASE_URL"),
        ("AI_MODEL", "AI_MODEL"),
    ):
        value = getattr(env, binding, "")
        if value:
            os.environ[setting] = str(value)

    return os.environ["DATABASE_URL"]
