# Implementation Plan - Cross-Border Payment Routing Engine

This plan covers the design and step-by-step implementation of the Cross-Border Payment Routing Engine as defined by the [technical specification](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/Cross-Border-Payment-Routing-Engine-Technical-Specification.md). We will build the application using FastAPI, SQLAlchemy 2.0 (async), PostgreSQL 16 running via Docker Compose, Alembic for migrations, and Pydantic v2.

## User Review Required

> [!IMPORTANT]
> **PostgreSQL via Docker Compose**: Since Docker is now active, we will add a `docker-compose.yml` to spin up a local PostgreSQL 16 container. The default `DATABASE_URL` in `.env` will point directly to this container: `postgresql+asyncpg://postgres:postgres@localhost:5432/routing_engine`.

> [!NOTE]
> **Settlement Simulator**: The background settlement simulation runs as an in-process `asyncio.create_task` fire-and-forget background job. In a production environment, this would be handled by a task worker (e.g., Celery/Arq), but for this MVP, an async loop task is standard and sufficient.

## Proposed Changes

We will organize the code under an `app` directory for clean modularity.

---

### Project Configuration & Setup

We will create the core dependency management and application setup files.

#### [NEW] [requirements.txt](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/requirements.txt)
Define project dependencies:
* `fastapi` & `uvicorn` (web framework and server)
* `sqlalchemy[asyncio]` & `asyncpg` (database ORM and driver)
* `pydantic` & `pydantic-settings` (data validation and configuration)
* `alembic` (database migrations)
* `pytest` & `pytest-asyncio` & `hypothesis` & `httpx` (testing stack)

#### [NEW] [docker-compose.yml](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/docker-compose.yml)
Spin up PostgreSQL 16:
* Service name: `db`
* Image: `postgres:16-alpine`
* Port mapping: `5432:5432`
* Environment variables: `POSTGRES_USER=postgres`, `POSTGRES_PASSWORD=postgres`, `POSTGRES_DB=routing_engine`

#### [NEW] [.env.example](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/.env.example)
Define template for local environment variables:
* `DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/routing_engine`
* `FX_DEFAULT_SPREAD=0.50`
* `SETTLEMENT_DELAY_MIN=1`
* `SETTLEMENT_DELAY_MAX=3`

#### [NEW] [README.md](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/README.md)
Project documentation explaining startup, seeding database, and running tests.

---

### Database Layer & Alembic

#### [NEW] [alembic.ini](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/alembic.ini)
Standard Alembic configuration pointing to the async migrations environment.

#### [NEW] [app/database.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/database.py)
SQLAlchemy async engine, session factory, and base class declaration.

#### [NEW] [app/models/base.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/base.py)
Shared declarative base and common model mixins.

#### [NEW] [app/models/route.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/route.py)
SQLAlchemy representation of the `routes` table.

#### [NEW] [app/models/exchange.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/exchange.py)
SQLAlchemy representation of the `exchange_rates` table.

#### [NEW] [app/models/transaction.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/transaction.py)
SQLAlchemy representation of the `transactions` table, mapping transaction statuses and properties.

#### [NEW] [app/models/settlement.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/settlement.py)
SQLAlchemy representation of the `settlements` table.

#### [NEW] [app/models/audit.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/audit.py)
SQLAlchemy representation of the `audit_logs` table.

---

### Business Logic Layer (Engines & Services)

#### [NEW] [app/services/fx.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/fx.py)
* Encapsulates the `convert` logic applying spreads and handling missing conversion pairs.

#### [NEW] [app/services/fee.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/fee.py)
* Calculates absolute fees based on route specific percents and fixed items.

#### [NEW] [app/services/scoring.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/scoring.py)
* Normalizes costs, latency, and success rates.
* Scores candidate routes and breaks ties according to the specification.

#### [NEW] [app/services/settlement.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/settlement.py)
* Implements the background simulation worker.
* Runs non-blocking asyncio tasks that resolve payments to COMPLETED or FAILED based on success rates.

#### [NEW] [app/services/payment.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/payment.py)
* Main orchestrator coordinating input, route discovery, scoring, FX conversion, fee subtraction, and simulation kickoff.
* Implements transactional safety: every state transition writes to the audit log in the same database transaction.

---

### API Layer & Endpoints

#### [NEW] [app/schemas/payment.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/schemas/payment.py)
Pydantic schemas for requests, responses, and validation structures.

#### [NEW] [app/api/v1/payments.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/api/v1/payments.py)
Endpoints for creating payments (`POST /payments`), reading payment state (`GET /payments/{id}`), querying history (`GET /payments`), and cancelling active transfers (`POST /payments/{id}/cancel`).

#### [NEW] [app/api/v1/routes.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/api/v1/routes.py)
Endpoints to fetch and search routes.

#### [NEW] [app/api/v1/admin.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/api/v1/admin.py)
Endpoint to upsert and refresh exchange rates.

#### [NEW] [app/main.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/main.py)
FastAPI application initializer, registering exception handlers, middlewares, routers, and lifespans.

---

### Verification & Testing

#### [NEW] [tests/conftest.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/tests/conftest.py)
Standard Pytest async database setup, fixtures for mock sessions, and seeded data.

#### [NEW] [tests/test_scoring.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/tests/test_scoring.py)
* Property-based tests (Hypothesis) for normalization and route scoring engines to prove mathematical boundary conditions.

#### [NEW] [tests/test_state_machine.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/tests/test_state_machine.py)
* Validates correct transitions (e.g. `CREATED -> ROUTE_SELECTED -> FX_CONVERTED -> SETTLING -> COMPLETED/FAILED`).
* Asserts that invalid transitions raise the correct domain exceptions.

#### [NEW] [tests/test_api.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/tests/test_api.py)
* Integration tests verifying idempotency behavior, route discovery failures, and complete workflows.

---

## Verification Plan

### Automated Tests
Run the pytest suite to assert correctness:
```bash
python -m pytest tests/ -v
```

### Manual Verification
1. Spin up PostgreSQL 16 container:
   ```bash
   docker compose up -d
   ```
2. Run local web server:
   ```bash
   python -m uvicorn app.main:app --reload
   ```
3. Seed initial data (US -> NG routes and FX exchange rate).
4. Send client requests using PowerShell or curl to test idempotency, routing, scoring, and automated simulated settlement.
