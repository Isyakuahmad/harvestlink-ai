import os

from app import db, models  # noqa: F401

database_url = os.environ.get("DATABASE_URL", "")
if not database_url:
    raise SystemExit("Set DATABASE_URL to the target database before running this script.")

if database_url.startswith(("postgres://", "postgresql://")):
    db.configure_database(database_url)

db.Base.metadata.create_all(bind=db.engine)
print("Database tables created or already present.")
