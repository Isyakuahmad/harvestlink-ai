#!/usr/bin/env bash
# Starts the HarvestLink web app and its background worker inside a free web host.
set -eu
APP_DIR="${APP_DIR:-/app}"
cd "$APP_DIR"
export PYTHONPATH="$APP_DIR/backend"

for name in SECRET_KEY ADMIN_EMAIL ADMIN_PASSWORD; do
  if [ -z "$(printenv "$name")" ]; then
    echo "Missing environment variable: $name. Add it under the Environment tab." >&2
    exit 1
  fi
done

alembic upgrade head
python - <<'PY'
import os

from app.create_admin import create_admin
from app.db import SessionLocal

with SessionLocal() as db:
    try:
        create_admin(db, os.environ["ADMIN_EMAIL"], "Administrator", os.environ["ADMIN_PASSWORD"])
        print("Administrator created")
    except ValueError:
        print("Administrator already exists")
PY

python -m app.workflow_execution &
uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" &
# Fill in the demo accounts once the web app is up. A failure here must not stop the app.
python deploy/seed_demo.py &

# If the web app or the worker stops, stop the container so it restarts cleanly.
wait -n
exit 1
