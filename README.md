# HarvestLink AI

**From Harvest to Market, Intelligently.**

A multi-agent platform for coordinating Nigerian agricultural supply chains across farmers/cooperatives and buyers, with a design that can expand to logistics and storage partners.

## Current implementation

### Foundation
- FastAPI backend, JWT authentication and role-aware access.
- SQLAlchemy persistence with Alembic migrations.
- SQLite for local development/tests; PostgreSQL for deployment.
- Ruff and pytest CI.

### Workflow 1 — Farmer → Trust → Buyer Matching → Orchestrator
The offer workflow is durably queued and executed by a separate worker process.

1. A farmer submits a structured produce offer.
2. Farmer Agent normalizes the offer fields.
3. Trust Agent records checks and marks identity as unverified until independent verification exists.
4. Buyer Matching Agent compares the offer with active, persisted buyer requirements.
5. Orchestrator stores the result and each agent's task trace.

The workflow creates internal match suggestions only. It does not publish listings, contact buyers, or make commercial commitments. Buyer matching uses exact crop normalization, kg/tonne conversion, stated quantity ranges (smaller lots are shown as partial supply; lots above the maximum are excluded), coarse location overlap and quality-term checks. Price is deliberately not scored until price basis and unit are captured consistently.

### API endpoints

- POST /api/v1/buyer-requirements — authenticated buyer creates a demand requirement.
- GET /api/v1/buyer-requirements — list the signed-in user's requirements.
- POST /api/v1/workflows/produce-offers — authenticated farmer queues an offer workflow. Requires an `Idempotency-Key` header (8–128 characters); returns HTTP 202 with a workflow ID.
- GET /api/v1/workflows/{workflow_run_id} — farmer polls their own workflow status/result, including retry state and last error.
- POST /api/v1/workflows/{workflow_run_id}/retry — farmer requeues their own exhausted/failed workflow.

Use the interactive API docs at /docs to try the endpoints. Public farmer registration creates an unverified farmer account and a pending verification case. Buyer registration is available at `POST /api/v1/auth/register/buyer`; it creates a buyer profile and a pending verification case. Buyer demand creation is blocked until an administrator approves the buyer.

#
### Durable workflow worker

The API process only validates and persists the request; it does not execute the agent chain in the HTTP request. Start at least one worker alongside the API:

```bash
cd backend
python -m app.workflow_execution
```

The worker claims due records from `workflow_runs`, stores a checkpoint after each agent stage, and retries failed runs with exponential backoff (2, 4, 8, 16 seconds; capped at 5 minutes) up to five attempts. Stale worker claims can be recovered after five minutes. A failed run can be manually requeued by its owning farmer. Run the API and worker against the same database.

Clients must reuse the same `Idempotency-Key` when retrying the same HTTP request. Reusing a key with a different normalized request returns HTTP 409. Workflow execution is at-least-once at the worker level; completed agent checkpoints and transaction commits prevent completed stages from being repeated. External side effects must remain behind their own idempotency protections before they are added to this workflow.


## Buyer onboarding and human approval
- `POST /api/v1/auth/register/buyer` — buyer account plus organization/contact profile.
- `GET /api/v1/admin/verification-cases` — administrator review queue.
- `POST /api/v1/admin/verification-cases/{case_id}/decision` — approve or reject with a mandatory reason.
- Farmer identity approval changes the farmer verification state. A produce listing is reviewed separately; it can only be approved after its farmer identity is verified.
- Buyer approval unlocks buyer requirement creation.
- Every decision is recorded in the audit log.
- Rejected users/listings remain blocked.

Create the administrator from the server, after running `alembic upgrade head`:

```bash
cd backend
python -m app.create_admin admin@example.com
```

With Docker Compose: `docker compose exec api python -m app.create_admin admin@example.com`.
The command asks for a password. It will not promote an existing account, and public
registration never creates an administrator.

Listings and buyer contact remain gated; approval records do not themselves send messages, publish data externally, or make commercial commitments.

## Local setup

Requires Python 3.11+.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --app-dir backend
```

API docs: http://127.0.0.1:8000/docs

## Database migrations

Apply all pending migrations:

```bash
alembic upgrade head
```

Create a migration after changing SQLAlchemy models:

```bash
alembic revision --autogenerate -m "describe the schema change"
```

Review every generated migration before applying it. Autogenerate is a draft, not a substitute for reviewing data preservation, constraints, indexes, defaults and downgrade behavior.

Inspect migration state:

```bash
alembic current
alembic history
```

Roll back one revision when safe:

```bash
alembic downgrade -1
```

For a fresh database, run migrations before starting the API. The application does not create database tables on startup. Back up production data before applying migrations; test upgrades and rollbacks against a copy first. Keep database credentials in environment variables and never commit them.

## Quality checks

```bash
ruff check .
pytest
```

Never commit credentials. Replace SECRET_KEY before deployment. Public registration never accepts a role field. Admin accounts are created only with `python -m app.create_admin` on the server.


## WhatsApp Farmer Agent, plant health and climate

The WhatsApp adapter uses Meta's WhatsApp Cloud API webhook. It is opt-in: a farmer signs in to HarvestLink, requests a one-time linking code for their E.164 phone number, then sends `LINK CODE` to the official WhatsApp business number. Only the verified linked number can create farm records.

### Configure Meta WhatsApp Cloud API

Set these environment variables in the deployment secret manager (never commit real values):

- `WHATSAPP_VERIFY_TOKEN`: a long random token used for Meta webhook verification.
- `WHATSAPP_APP_SECRET`: Meta app secret used to validate `X-Hub-Signature-256`.
- `WHATSAPP_ACCESS_TOKEN`: server-side permanent/system-user token with permission to send WhatsApp messages.
- `WHATSAPP_PHONE_NUMBER_ID`: the Meta phone number ID.
- `WHATSAPP_GRAPH_API_VERSION`: supported Graph API version, default `v21.0`.

Configure the Meta webhook callback as `https://YOUR_API_HOST/api/v1/whatsapp/webhook`, subscribe to the `messages` field, and set the verify token to the exact configured value. HTTPS is required. Do not expose access tokens in the dashboard or logs.

### Farmer interaction

Examples:
- `I planted 3 hectares of maize today`
- `I bought 20 bags of fertiliser for ₦850,000`
- `My tomato leaves have yellow spots`
- `WEATHER` or share a WhatsApp location attachment

Activity extraction is deliberately deterministic and limited to supported phrases. The agent creates a pending draft and asks the farmer to reply `YES` before the activity is saved; `NO` cancels it. A matching active crop season must exist. Unsupported messages are not silently written into the ledger.

### Plant health and pesticide safety

Plant health reports are stored as cases for follow-up. Current symptom grouping is preliminary IPM guidance, not an image diagnosis. WhatsApp image media IDs are retained as references; media download, malware scanning and image-model assessment are not enabled in this milestone. Farmers are asked for crop, symptoms, onset and affected area. The service does not prescribe a chemical, brand, concentration or spray rate. Any pesticide use must be based on correct pest identification, current Nigerian registration for the intended crop and target, and the product label; extension review is recommended for severe or spreading problems.

### Climate

`GET /api/v1/climate/forecast?latitude=...&longitude=...` returns a three-day forecast from Open-Meteo for an authenticated farmer. A farmer can share their location through WhatsApp; the coordinates are stored against their linked channel and used when they request WEATHER. Forecasts are estimates and should not be treated as field measurements.

### API routes

- `POST /api/v1/whatsapp/link-challenge` (authenticated farmer)
- `GET /api/v1/whatsapp/webhook` (Meta verification)
- `POST /api/v1/whatsapp/webhook` (signed Meta events)
- `POST /api/v1/plant-health/cases` and `GET /api/v1/plant-health/cases`
- `GET /api/v1/climate/forecast`

Apply migration `alembic upgrade head` before running this release.


## Buyer interest and procurement transactions

The procurement workflow is available to verified marketplace participants:

- `GET /api/v1/marketplace/supply` — verified buyers see how much matching produce exists for each request. Nothing is reserved.
- `GET /api/v1/marketplace/matches` — verified buyers view eligible matches for their own active requirements. Only approved listings from verified farmers are shown.
- `POST /api/v1/marketplace/matches/{match_id}/interest` — buyer expresses interest without creating a commitment.
- `GET /api/v1/interests` — buyer or farmer views their own interest records.
- `POST /api/v1/interests/{interest_id}/response` — farmer accepts, declines or requests clarification.
- `POST /api/v1/interests/{interest_id}/terms` — buyer proposes quantity, unit, price per unit, currency, delivery location and date after farmer acceptance.
- `POST /api/v1/transactions/{transaction_id}/confirm` — farmer confirms the proposed terms. The accepted terms are stored as a separate snapshot.
- `GET /api/v1/transactions` and `GET /api/v1/transactions/{transaction_id}` — participants view only their own transactions and event history.
- `POST /api/v1/transactions/{transaction_id}/delivery` — the farmer reports delivery with a note.
- `POST /api/v1/transactions/{transaction_id}/delivery/confirm` — the buyer confirms receipt. Only then is the transaction `delivered`.

Migration `0006_procurement_transactions` adds interest, transaction and event tables. Apply it with `alembic upgrade head`.

A delivery report is a participant-submitted record, not independent proof that goods were delivered. A logistics booking is only marked confirmed after both the buyer and farmer approve a provider quote and that verified provider confirms it. No payment is performed by the platform.

### Logistics provider workflow

- `POST /api/v1/auth/register/logistics-provider` — create a provider account and profile; administrator verification is required.
- `POST /api/v1/transactions/{transaction_id}/logistics-requests` — buyer or farmer requests transport after transaction terms are confirmed.
- `GET /api/v1/logistics/requests` — verified providers view open requests.
- `POST /api/v1/logistics/requests/{request_id}/quotes` — verified provider submits a quotation.
- `GET /api/v1/transactions/{transaction_id}/logistics-quotes` — transaction participants compare quotes.
- `POST /api/v1/logistics/quotes/{quote_id}/approve` — buyer and farmer each record approval.
- `GET /api/v1/logistics/my-quotes` — provider views submitted quotations and approval status.
- `POST /api/v1/logistics/quotes/{quote_id}/provider-confirm` — provider confirms booking only after both approvals.
- `POST /api/v1/transactions/{transaction_id}/issue` — participant records an issue against an active transaction.

Migration `0007_logistics_quotes` adds provider profiles, quote requests and quotations. Run `alembic upgrade head`.

### Aggregator, storage and market intelligence

The dashboard now exposes the existing verified-participant workflows:
- Buyer profile types include exporter, wholesaler, retailer, processor, aggregator/storekeeper and independent storage operator.
- Aggregators can record stock lots only when they hold the stock and provide an ownership/lot reference. Buyers can submit price-and-quantity offers; aggregator acceptance reserves stock, and cancellation releases the reservation.
- Aggregators can request compatible storage for their own stock. Storage operators register facilities with accepted commodities and capacity, then review and accept requests. Stock ownership remains with the aggregator.
- Farmers can attach HTTPS evidence links to activity records, create scoped expiring report links for a named recipient, and revoke access.
- Verified participants can submit sourced market-price observations. Observations remain pending until an administrator reviews them; only approved observations appear in market summaries.
- Administrators can review farmer evidence and market observations and inspect the audit log.
- Farmer dashboard tools include WhatsApp link challenges, crop-health case recording and three-day weather forecasts. Live WhatsApp delivery still requires Meta credentials, an HTTPS webhook and the official business number.

Additional endpoints:
- `GET /api/v1/auth/profile` — signed-in participant profile details.
- `GET /api/v1/storage/profile` and `GET /api/v1/storage/bookings` — own facility and booking views.
- `GET /api/v1/farm-records/admin/evidence` — administrator evidence review queue.
- `GET /api/v1/market-intelligence/admin/observations` — administrator market observation review queue.
- `GET /api/v1/admin/audit-logs` — recent administrative audit records.



### Web dashboard

Open `/dashboard` after starting the API. The responsive role-based workspace supports account registration and sign-in, administrator verification, farmer offers, buyer requirements and matches, buyer interest, farmer responses, transaction terms, logistics quotations, approvals and provider confirmation. The API documentation remains available at `/docs`.

Live Meta WhatsApp credentials, real-world logistics partners, payment processing, and independent delivery verification are not configured by this MVP.


## Competition MVP demo and deployment

- [Demo walkthrough and clearly labelled sample data](docs/DEMO_SCRIPT.md)
- [Docker deployment, persistent storage and migration guide](docs/DEPLOYMENT.md)
- The interactive role-based workspace is served at `/dashboard`.


## Cloudflare Workers (experimental)

The earlier Cloudflare Python Worker deployment path is preserved as an experimental target. It is not deployed or production-verified, and its Hyperdrive ID remains a placeholder. Follow [the Cloudflare Workers guide](docs/CLOUDFLARE_WORKERS.md) for prerequisites, database migration, secrets, local validation and deployment checks. The current application schema is managed by Alembic; the old prototype's create-all database setup is not compatible with the current schema.
