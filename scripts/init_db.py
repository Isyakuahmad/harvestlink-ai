import os

from app import models  # noqa: F401
from app.db import Base, engine, configure_database

if not os.environ.get("DATABASE_URL"):
    raise SystemExit("Set DATABASE_URL to the target database before running this script.")

if os.environ["DATABASE_URL"].startswith(("postgres://", "postgresql://")):
    configure_database(os.environ["DATABASE_URL"])
    from app.db import engine

Base.metadata.create_all(bind=engine)
print("Database tables created or already present.")
