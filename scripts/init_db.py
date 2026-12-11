import os

from app import models  # noqa: F401
from app.db import Base, engine

if not os.environ.get("DATABASE_URL"):
    raise SystemExit("Set DATABASE_URL to the target database before running this script.")

Base.metadata.create_all(bind=engine)
print("Database tables created or already present.")
