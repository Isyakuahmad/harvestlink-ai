# HarvestLink AI — deployment guide

## Current deployment boundary

This is a competition MVP deployment guide, not a claim of production-scale readiness. The local default is SQLite. PostgreSQL URL normalization and the psycopg 3 driver are included, and CI now applies Alembic migrations and checks the FastAPI health endpoint against a PostgreSQL 16 service. The actual Render deployment, managed-database concurrency and restore process still need to be verified before production use. SQLite deployments require one application instance and a persistent writable disk; do not run multiple replicas against one SQLite file.

## Required environment

Copy `.env.example` to `.env` and set:

| Variable | Deployment value / guidance |
|---|---|
| `APP_NAME` | `HarvestLink AI` |
| `ENVIRONMENT` | `production` |
| `DEBUG` | `false` |
| `DATABASE_URL` | `sqlite:////data/harvestlink.db` when using the Docker volume below |
| `SECRET_KEY` | Unique random secret of at least 32 characters; never use the example value |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Keep short; default is 30 |\n| `WORKFLOW_WORKER_ENABLED` | `false` for Docker Compose with a separate worker; `true` only for the single-instance Render demo |
| `WHATSAPP_VERIFY_TOKEN` | Optional; set only when configuring the Meta webhook |
| `WHATSAPP_APP_SECRET` | Optional Meta app secret; store as a secret |
| `WHATSAPP_ACCESS_TOKEN` | Optional Meta access token; store as a secret |
| `WHATSAPP_PHONE_NUMBER_ID` | Optional Meta phone-number ID |

Generate a secret, for example, with `openssl rand -hex 32`. Do not commit `.env`, credentials, access tokens or real participant data. Use HTTPS at the public reverse proxy or hosting platform. Set `DEBUG=false`.

The Meta variables are optional for the web MVP. Live WhatsApp messaging is not enabled until the Meta app, phone number, webhook URL, verification token and signature secret are correctly configured and tested.

## Docker Compose (recommended)

```bash
docker compose up -d --build
```

This runs the migrations, then starts the API and the workflow worker on one shared volume.
Farmer offers stay queued if the worker is not running. Compose uses
`sqlite:////data/harvestlink.db`; set `COMPOSE_DATABASE_URL` to use another database.

## Docker build and run

Build from the repository root:

```bash
docker build -t harvestlink-ai:demo .
```

Create a persistent volume and run database migrations before starting the web process:

```bash
docker volume create harvestlink-data
docker run --rm --env-file .env -v harvestlink-data:/data harvestlink-ai:demo alembic upgrade head
docker run -d --name harvestlink-ai --restart unless-stopped -p 8000:8000 --env-file .env -v harvestlink-data:/data harvestlink-ai:demo
docker run -d --name harvestlink-worker --restart unless-stopped --env-file .env -v harvestlink-data:/data harvestlink-ai:demo python -m app.workflow_execution
```

The image includes the Alembic configuration and migration directory. The dashboard HTML is packaged with the Python application. The application listens on port 8000.

## Verify the deployment

- `GET /health` should return `{"status":"ok","database":"ok"}`.
- Open `/dashboard` for the role-based web workspace.
- Open `/docs` for the API reference.
- Confirm that the application can write to `/data` and that the volume remains attached after container replacement.

## Free competition-demo deployment on Render

The repository includes a `render.yaml` Blueprint for a temporary demo deployment. It creates:
- One free Docker web service running FastAPI and the durable workflow worker in the same process.
- One free PostgreSQL database, with SQLAlchemy/ Alembic configured to use psycopg 3.
- A generated production `SECRET_KEY`, production mode and a database health check.
- An opt-in first-deploy administrator bootstrap.

To use it, connect this repository and the `feature/farm-message-box` branch to Render, create a Blueprint from `render.yaml`, and provide `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` when prompted. The deploy command applies migrations before creating the administrator and starting Uvicorn. Remove `BOOTSTRAP_ADMIN_PASSWORD` from the service environment after the first successful deploy. Do not reuse the demo password elsewhere.

**Free-tier limitations:** Render free web services sleep after 15 minutes without traffic and may restart; the first request after sleep can take about a minute. The in-process workflow worker is asleep while the web service is spun down, then resumes when the service wakes. The free PostgreSQL database is limited to 1 GB, has no backups and expires after 30 days. This is suitable only for a short-lived competition demo, not a production service or long-term farmer record storage. Keep an export/backup of demo data and upgrade the database before expiry if the project continues. A separate always-on worker, persistent disk and production-grade database require paid resources.

The regular Docker Compose deployment continues to run the API and worker as separate services. Leave `WORKFLOW_WORKER_ENABLED=false` there; Compose starts `python -m app.workflow_execution` as its own worker.

### Cloudflare edge proxy

The FastAPI application, Alembic migrations and durable worker still run on Render; Cloudflare is an HTTPS edge proxy, not the Python runtime. The repository includes `cloudflare/worker.js` and `wrangler.toml` to forward dashboard, API and docs requests to the Render backend without caching authenticated responses.

After the Render service is deployed:
1. Install/use Wrangler and authenticate: `npx wrangler@latest login`.
2. Deploy the proxy: `npx wrangler@latest deploy`.
3. Set the backend origin as a Worker secret: `npx wrangler@latest secret put BACKEND_ORIGIN`. Enter the HTTPS Render service origin only, for example `https://harvestlink-ai-demo.onrender.com` (no path).
4. Open the Worker `workers.dev` URL. It should serve the HarvestLink dashboard at `/dashboard`, API docs at `/docs`, and health at `/health`.
5. If using a custom domain, attach it to the Worker in Cloudflare after the proxy works. Do not point it at the FastAPI service separately unless you intentionally want to bypass the edge proxy.

The Worker forwards the incoming path, query, method, authorization headers and body to the configured HTTPS backend. It rejects missing or non-HTTPS backend origins and sets `Cache-Control: no-store`. It does not store database records, run the agent workflow or replace the Render service.

## Administrator bootstrap

Create the administrator from the server, after running `alembic upgrade head`:

```bash
cd backend
python -m app.create_admin admin@example.com
```

With Docker Compose: `docker compose exec api python -m app.create_admin admin@example.com`.
The command asks for a password. It will not promote an existing account, and public
registration never creates an administrator. Then sign in and review pending verification cases. Do not use the administrator account for farmer, buyer or provider activity.

## Database operations

Run `alembic upgrade head` as a release step before deploying a new application version. Back up the SQLite database file on the persistent volume before migrations and on a regular schedule. Test restore procedures. Never delete the volume to resolve an application error.

## Current limitations

- SQLite is the supported default database configuration; this guide assumes a single application instance and persistent storage.
- No payment gateway, escrow, lending or automated settlement is connected.
- Logistics quotes and booking confirmations are records made by the participating provider and parties; no carrier network is integrated or dispatched automatically.
- Delivery notes are participant-submitted and are not independent proof of delivery.
- Meta WhatsApp credentials and production webhook configuration are not supplied by this repository.
- GPS fleet tracking, customs filing, automatic export approvals and multi-country integrations are outside this MVP.
- Use real KYC, privacy notices, consent, data-retention rules, security review and operational support procedures before a public commercial launch.
