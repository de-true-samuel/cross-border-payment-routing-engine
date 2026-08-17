# Walkthrough - Cross-Border Payment Routing Engine

I have successfully implemented the Cross-Border Payment Routing Engine according to the [Technical Specification](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/Cross-Border-Payment-Routing-Engine-Technical-Specification.md). Below is a summary of the accomplishments, changes made, and verification results.

## Changes Made

### 1. Project Configuration
* [requirements.txt](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/requirements.txt): Lists all necessary dependencies for FastAPI, SQLAlchemy, Alembic, Pydantic, and Pytest.
* [docker-compose.yml](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/docker-compose.yml): Configured PostgreSQL 16 Alpine container bound to port `5433` on the host to avoid port conflicts with native database instances.
* [.env](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/.env) & [.env.example](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/.env.example): Declared local environment variables.

### 2. Database & Migration Layer
* [app/database.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/database.py): Configured the async engine, session makers, and liveness helpers.
* [app/models/](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/): Created all five database models with SQLAlchemy 2.0 type mapping:
  * [Route](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/route.py) (routes)
  * [ExchangeRate](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/exchange.py) (exchange_rates)
  * [Transaction](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/transaction.py) (transactions)
  * [Settlement](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/settlement.py) (settlements)
  * [AuditLog](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/models/audit.py) (audit_logs)
* [migrations/env.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/migrations/env.py): Updated env script to run asynchronous schema migrations against PostgreSQL.

### 3. Business Logic Engines
* [app/services/exceptions.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/exceptions.py): Domain-specific exception definitions.
* [app/services/fx.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/fx.py): Exchange rate fetcher and customer-side spread calculations.
* [app/services/fee.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/fee.py): Computes percent and fixed fees in the source currency.
* [app/services/scoring.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/scoring.py): Implements normalization (0-100) for cost, latency, and success rates, and enforces tie-breaking logic.
* [app/services/settlement.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/settlement.py): Implements the asynchronous background simulator which updates settlements and transactions based on probabilistic success rates.
* [app/services/payment.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/services/payment.py): Orchestrates transaction creation, state transition validation, route discoverability, score logs, and background triggers.

### 4. REST API Endpoints
* [app/schemas/payment.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/schemas/payment.py): Pydantic validation request and response structures.
* [app/api/v1/payments.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/api/v1/payments.py): API routes for payments, retrieval, history, and cancellation.
* [app/api/v1/routes.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/api/v1/routes.py): Endpoint to fetch routes.
* [app/api/v1/admin.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/api/v1/admin.py): Administrative endpoint to upsert exchange rates.
* [app/main.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/app/main.py): Root FastAPI initialization registering endpoints, lifespans, health checking, and readiness indicators.

---

## Verification Results

### Automated Tests
I implemented a robust testing suite under the `tests/` directory:
* [tests/conftest.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/tests/conftest.py): Standardizes SQLite in-memory environment, seeds candidate routes/rates, overrides async dependency injectors, and overrides simulation delays to 0 for instant execution.
* [tests/test_scoring.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/tests/test_scoring.py): Includes property-based testing (Hypothesis) for normalization boundaries and asserts tie-breaking rules.
* [tests/test_state_machine.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/tests/test_state_machine.py): Validates transaction state machine transitions and blocks terminal transitions.
* [tests/test_api.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/tests/test_api.py): End-to-end client flows verifying liveness, readiness, admin updates, routing selection, idempotency key behavior (returning 201 on new, 200 on hit, 409 on conflict), and transaction cancellation.

#### Test Execution Command:
```bash
.venv/Scripts/python -m pytest
```

#### Test Execution Output:
```text
============================= test session starts =============================
platform win32 -- Python 3.14.3, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\user\Desktop\Kora\cross-border_payment_routing_engine
configfile: pytest.ini
plugins: anyio-4.14.2, hypothesis-6.165.0, asyncio-1.4.0
asyncio: mode=Mode.AUTO, debug=False, asyncio_default_fixture_loop_scope=function, asyncio_default_test_loop_scope=function
collected 14 items

tests\test_api.py .........                                              [ 64%]
tests\test_scoring.py ...                                                [ 85%]
tests\test_state_machine.py ..                                           [100%]

======================= 14 passed, 2 warnings in 1.44s ========================
```

---

## How to Run & Interact with the Application

### 1. Database Initialization
Verify your local PostgreSQL 16 container is running:
```bash
docker compose up -d
```

Ensure Alembic migrations are up to date:
```bash
.venv/Scripts/alembic upgrade head
```

### 2. Seeding Demo Data
To interact with the APIs, you should seed the initial corridors and exchange rates.
Create a scratch script [scratch/seed.py](file:///c:/Users/user/Desktop/Kora/cross-border_payment_routing_engine/scratch/seed.py) and execute it:
```bash
.venv/Scripts/python -m scratch.seed
```

### 3. Running the Server
Launch the FastAPI development server:
```bash
.venv/Scripts/python -m uvicorn app.main:app --reload
```
You can access the interactive Swagger API documentation at:
http://localhost:8000/docs
