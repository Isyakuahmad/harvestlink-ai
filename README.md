# HarvestLink AI

**From Harvest to Market, Intelligently.**

Nigeria-first agricultural sourcing and coordination platform for farmers, aggregators, suppliers, buyers, storage and logistics partners.

## Current MVP implementation

This branch adds working API and UI foundations for:

- Account registration, login and role-based access.
- Buyer sourcing requests and private request history.
- Supplier listings for farmers, traders and aggregators.
- Trust-verification submissions and administrator review endpoints.
- Deterministic buyer-to-supplier candidate matching.
- Farmer farm profiles, activity/production records and an evidence-based activity report.
- A sourced agricultural opportunities directory.
- A grounded Gemini-powered sourcing explanation endpoint.
- Optional MCP tools that call the authenticated REST API.
- Cloudflare Python Worker entrypoint and Hyperdrive configuration template.

**Matching is deliberately conservative.** A candidate must match commodity, quantity, unit and basic location rules; the listing must have administrator-reviewed quality and the supplier must have approved identity/business verification. Candidates still require direct supplier confirmation of live stock, price, quality and delivery. The platform does not claim a completed deal.

Farmer reports are farmer-provided activity records, not audited accounts, credit scores, loan approvals or guarantees of government support. Sharing a report with a lender or agency requires the farmer's consent.

## Local setup

Requires Python 3.12+ (Python 3.12 is used in CI).

```bash
virtualenv -p /usr/bin/python3.12 .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn app.main:app --reload --app-dir backend
```

Open the workspace at http://127.0.0.1:8000/app and API docs at http://127.0.0.1:8000/docs.

Run checks:

```bash
pytest
ruff check .
```

## Key API routes

| Feature | Route |
|---|---|
| Register / login / current user | `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/me` |
| Sourcing requests | `/api/v1/sourcing/requests` |
| Supplier listings | `/api/v1/supplier-listings` |
| Genuine candidate matching | `/api/v1/sourcing/requests/{id}/matches` |
| Trust evidence | `/api/v1/trust/verifications` |
| Admin trust review | `/api/v1/admin/trust/verifications/{id}/review` |
| Admin quality review | `/api/v1/admin/supplier-listings/{id}/quality-review` |
| Farmer farms and activities | `/api/v1/farmer/farms`, `/api/v1/farmer/activities` |
| Farmer report | `/api/v1/farmer/records/report` |
| Agricultural opportunities | `/api/v1/opportunities` |
| Admin publish opportunity | `/api/v1/opportunities/admin` |
| AI sourcing explanation | `/api/v1/agent/assist` |

## Enable the AI sourcing assistant

Set `GEMINI_API_KEY` in your local `.env` file. The default model is `gemini-2.5-flash`; change `GEMINI_MODEL` if needed. The assistant receives only the buyer request and candidate listings returned by the deterministic matching engine. It cannot create or confirm listings.

Without a Gemini key, the matching API remains available, but the AI explanation endpoint returns HTTP 503 with a configuration message.

## Administrator setup

Public registration cannot create administrator accounts. Create a normal account first, then run the promotion command against the same database:

```bash
PYTHONPATH=backend python scripts/promote_admin.py admin@example.com
```

Administrator-only routes are available in `/docs`. Review original evidence before approving identity, business or product quality. Do not approve a record based only on a supplier's own description.

To initialise a fresh deployment database:

```bash
PYTHONPATH=backend python scripts/init_db.py
```

This script creates missing tables; it is not a general schema migration tool. Back up production data before schema changes.

## Optional MCP integration

The MCP adapter is a separate optional process and is not required for the web application or the AI agent. Install it with:

```bash
pip install -e ".[mcp]"
```

Set a valid HarvestLink user token and API URL, then run:

```bash
export HARVESTLINK_API_URL=http://127.0.0.1:8000
export HARVESTLINK_ACCESS_TOKEN="YOUR_USER_ACCESS_TOKEN"
PYTHONPATH=backend python -m app.mcp_server
```

It exposes authenticated tools for the user's own sourcing requests, verified candidates, farmer report and published opportunities. Keep the access token private. MCP is intentionally separate from the Cloudflare Worker deployment until its SDK and transport compatibility have been tested there.

## Cloudflare deployment preparation

Cloudflare documents FastAPI support in Python Workers and synchronous SQLAlchemy support through Hyperdrive. Hyperdrive connects the Worker to an external PostgreSQL database; it is not a PostgreSQL database by itself. The Worker configuration is in `wrangler.jsonc`, with a placeholder Hyperdrive ID.

1. Create or obtain a PostgreSQL database (a free-tier provider can be used if available).
2. Install the optional Cloudflare dependency and Workers tooling.
3. Create a Hyperdrive configuration that points to the PostgreSQL database.
4. Replace `REPLACE_WITH_HYPERDRIVE_CONFIG_ID` in `wrangler.jsonc`.
5. Set the Worker secrets `SECRET_KEY` and `GEMINI_API_KEY` (Gemini is optional).
6. Initialise the PostgreSQL schema using `scripts/init_db.py` with the database connection string.
7. Test locally with `uv run pywrangler dev`, then deploy with `uv run pywrangler deploy`.

Example Hyperdrive creation command (use your actual database URL; do not commit it):

```bash
npx wrangler hyperdrive create harvestlink-db --connection-string="YOUR_POSTGRES_CONNECTION_STRING"
```

Cloudflare setup commands:

```bash
uv sync --group cloudflare --extra cloudflare
uv run pywrangler dev
uv run pywrangler deploy
```

Set secrets with Wrangler, not in source control:

```bash
npx wrangler secret put SECRET_KEY
npx wrangler secret put GEMINI_API_KEY
```

**Deployment is not yet verified.** The Python Workers runtime supports packages that have compatible Pyodide/PyEmscripten wheels; validate every dependency (especially password-hashing dependencies) with `pywrangler dev` before production. The current Worker entrypoint reads the documented Python Hyperdrive fields (`host`, `port`, `user`, `password`, `database`) and builds a `pg8000` SQLAlchemy URL. It serializes API database requests with an async lock because Cloudflare currently requires serialized synchronous SQLAlchemy access. Gemini calls use asynchronous `httpx`, which is more suitable for the Workers network runtime. SQLite is for local development only.

## Important implementation limits before production

- Development startup uses `create_all` and a small compatibility migration for the admin flag. Use deliberate migrations for later schema changes.
- Trust evidence is currently represented by a secure evidence reference and notes; file upload/storage is not implemented.
- Admin review actions are API-only and should be performed through authenticated administrator accounts.
- Opportunity records must be entered from official sources and rechecked; no programme is invented or automatically assumed active.
- The farmer report is a record summary, not an official bank/government form.
- Matching is a deterministic shortlist, not a contract or inventory guarantee.
- WhatsApp automation, logistics booking, storage booking and multi-agent orchestration are later integrations, not claimed as complete.

## Security

Never commit `.env`, API keys, access tokens, database URLs or private evidence. Replace the development secret before deployment. Keep buyer requests and farmer records scoped to their owners. Do not use the demo database for real identity documents or sensitive farmer records.
