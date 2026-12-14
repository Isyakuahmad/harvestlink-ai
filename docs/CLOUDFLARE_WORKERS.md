# Cloudflare Workers deployment (experimental)

HarvestLink retains a Cloudflare Python Workers entrypoint, but this deployment target has
not been deployed or verified. The Wrangler Hyperdrive ID is deliberately a placeholder.
Do not deploy until the account-specific binding and runtime checks below are complete.

## Architecture

- backend/app/worker.py adapts the FastAPI application to the Python Workers ASGI runtime.
- backend/app/cloudflare.py maps Cloudflare bindings to the settings used by the current app.
- Hyperdrive supplies PostgreSQL connection fields; it is not a database. A separately hosted
  PostgreSQL database is required.
- The Worker serializes HTTP requests because the application currently uses synchronous
  SQLAlchemy sessions with Hyperdrive.
- Gemini integration uses the app's OpenAI-compatible endpoint settings (AI_API_KEY,
  AI_BASE_URL, and AI_MODEL).

## Prerequisites

1. A Cloudflare account with Python Workers support enabled for the account.
2. A PostgreSQL database with a backup and restricted credentials.
3. A Hyperdrive configuration pointing to that database.
4. A real SECRET_KEY and Gemini API key stored as Worker secrets.

Install the optional Worker dependencies in a supported local Python environment:

    uv sync --extra cloudflare --group cloudflare

Create the Hyperdrive configuration using the database URL locally; never commit that URL:

    npx wrangler hyperdrive create harvestlink-db --connection-string="YOUR_POSTGRES_CONNECTION_STRING"

Copy the returned Hyperdrive configuration ID into wrangler.jsonc, replacing
REPLACE_WITH_HYPERDRIVE_CONFIG_ID. Keep the placeholder in source control until an
actual deployment is intentionally configured.

Set secrets interactively:

    npx wrangler secret put SECRET_KEY
    npx wrangler secret put AI_API_KEY

Set any optional AI_BASE_URL override as a Worker variable or secret. The default
Gemini-compatible endpoint is configured in the application. AI_MODEL is set in
wrangler.jsonc and can be changed there.

## Database setup

This repository's current schema is managed by Alembic. Do not use the old prototype's
scripts/init_db.py / create_all setup against the current application schema.

For a genuinely new database, run the current migrations using the current application
revision and a protected connection string:

    DATABASE_URL="postgresql+pg8000://..." alembic upgrade head

On Windows PowerShell, set the environment variable with $env:DATABASE_URL first.
Never put the connection string in shell history, source control, screenshots, or logs.

The earlier prototype's schema is not automatically compatible with the current Alembic
history. Since the prototype Worker was not deployed, no live-service migration is assumed
by this guide. If a local or separately hosted prototype database contains records that
must be retained, export and map those records deliberately before using this schema.

## Local validation and deployment

Validate the Worker locally before deployment:

    uv run pywrangler dev

Then, only after the local Worker, Hyperdrive connection, database migrations, health route,
authentication, and required API routes have been checked:

    uv run pywrangler deploy

A successful CI run for the Docker/FastAPI application does not certify the Cloudflare
runtime. In particular, verify the installed Python Workers runtime, ASGI adapter,
SQLAlchemy/pg8000 compatibility, Argon2 password hashing, and Hyperdrive behavior in the
target account before treating this deployment as production-ready.
