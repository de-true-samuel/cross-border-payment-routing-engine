import pytest
import asyncio
from decimal import Decimal
import uuid
from sqlalchemy import select
from app.models.transaction import Transaction, TransactionStatus
from app.models.settlement import Settlement, SettlementStatus
from app.models.audit import AuditLog, AuditEventType
from app.models.route import Route

pytestmark = pytest.mark.asyncio

async def test_health_check(client):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}

async def test_readiness_check(client):
    res = await client.get("/ready")
    assert res.status_code == 200
    assert res.json() == {"status": "ready"}

async def test_admin_upsert_rate(client):
    res = await client.put(
        "/api/v1/admin/exchange-rates",
        json={
            "from_currency": "USD",
            "to_currency": "EUR",
            "rate": 0.92000000,
            "spread_percent": 0.3000
        }
    )
    assert res.status_code == 200
    data = res.json()
    assert data["from_currency"] == "USD"
    assert data["to_currency"] == "EUR"
    assert float(data["rate"]) == 0.92
    assert float(data["spread_percent"]) == 0.3

async def test_list_routes(client, seed_data):
    res = await client.get("/api/v1/routes?source_country=US&destination_country=NG")
    assert res.status_code == 200
    routes = res.json()
    assert len(routes) == 3

async def test_create_payment_flow(client, seed_data, db_session):
    payload = {
        "source_country": "US",
        "destination_country": "NG",
        "source_currency": "USD",
        "destination_currency": "NGN",
        "amount": 1000.00,
        "idempotency_key": str(uuid.uuid4())
    }
    
    # 1. Create payment
    res = await client.post("/api/v1/payments", json=payload)
    assert res.status_code == 201
    tx_data = res.json()
    tx_id = tx_data["id"]
    assert tx_data["status"] == "SETTLING"
    assert float(tx_data["amount"]) == 1000.00
    assert tx_data["selected_route"] is not None
    assert tx_data["settlement"] is not None
    assert tx_data["selected_route"]["name"] in ["Stablecoin Corridor", "Bank Transfer Corridor", "Premium Banking Corridor"]

    # 2. Wait for simulation background task to execute
    await asyncio.sleep(0.1)

    # 3. Retrieve payment and check terminal status
    res_get = await client.get(f"/api/v1/payments/{tx_id}")
    assert res_get.status_code == 200
    tx_final = res_get.json()
    assert tx_final["status"] in ["COMPLETED", "FAILED"]
    assert tx_final["settlement"]["status"] in ["COMPLETED", "FAILED"]

    # 4. Verify audit logs exist
    stmt = select(AuditLog).where(AuditLog.transaction_id == uuid.UUID(tx_id))
    audit_res = await db_session.execute(stmt)
    logs = audit_res.scalars().all()
    
    event_types = [log.event_type for log in logs]
    assert AuditEventType.TRANSACTION_CREATED in event_types
    assert AuditEventType.ROUTE_SELECTED in event_types
    assert AuditEventType.FX_CONVERTED in event_types
    assert AuditEventType.SETTLEMENT_STARTED in event_types
    assert (
        AuditEventType.SETTLEMENT_COMPLETED in event_types or 
        (AuditEventType.SETTLEMENT_FAILED in event_types and AuditEventType.TRANSACTION_FAILED in event_types)
    )

async def test_idempotency(client, seed_data):
    ikey = str(uuid.uuid4())
    payload = {
        "source_country": "US",
        "destination_country": "NG",
        "source_currency": "USD",
        "destination_currency": "NGN",
        "amount": 1000.00,
        "idempotency_key": ikey
    }

    # First request
    res1 = await client.post("/api/v1/payments", json=payload)
    assert res1.status_code == 201
    data1 = res1.json()

    # Second request with identical payload
    res2 = await client.post("/api/v1/payments", json=payload)
    assert res2.status_code == 200
    data2 = res2.json()
    assert data1["id"] == data2["id"]

    # Third request with different payload (amount modified)
    payload["amount"] = 2000.00
    res3 = await client.post("/api/v1/payments", json=payload)
    assert res3.status_code == 409
    assert "Idempotency key already used with different payload" in res3.json()["detail"]

async def test_routing_failure_no_routes(client, seed_data):
    payload = {
        "source_country": "US",
        "destination_country": "FR",
        "source_currency": "USD",
        "destination_currency": "EUR",
        "amount": 1000.00,
        "idempotency_key": str(uuid.uuid4())
    }
    
    res = await client.post("/api/v1/payments", json=payload)
    assert res.status_code == 422
    assert "No eligible routes" in res.json()["detail"]

async def test_routing_failure_fx_missing(client, seed_data, db_session):
    # Seed a new route from US to FR, but ensure there is no exchange rate USD -> EUR
    r = Route(
        name="French Banking Route",
        source_country="US",
        destination_country="FR",
        source_currency="USD",
        destination_currency="EUR",
        fee_percent=Decimal("1.0000"),
        fixed_fee=Decimal("0.0000"),
        avg_latency_minutes=10,
        success_rate=Decimal("0.9500"),
        max_amount=Decimal("100000.0000"),
        min_amount=Decimal("1.0000"),
        is_active=True
    )
    db_session.add(r)
    await db_session.commit()

    payload = {
        "source_country": "US",
        "destination_country": "FR",
        "source_currency": "USD",
        "destination_currency": "EUR",
        "amount": 1000.00,
        "idempotency_key": str(uuid.uuid4())
    }

    res = await client.post("/api/v1/payments", json=payload)
    assert res.status_code == 422
    assert "No exchange rate found" in res.json()["detail"]

async def test_cancel_active_payment(client, seed_data):
    payload = {
        "source_country": "US",
        "destination_country": "NG",
        "source_currency": "USD",
        "destination_currency": "NGN",
        "amount": 1000.00,
        "idempotency_key": str(uuid.uuid4())
    }
    
    res = await client.post("/api/v1/payments", json=payload)
    assert res.status_code == 201
    tx_id = res.json()["id"]

    # Cancel payment immediately
    res_cancel = await client.post(f"/api/v1/payments/{tx_id}/cancel")
    assert res_cancel.status_code == 200
    tx_cancelled = res_cancel.json()
    assert tx_cancelled["status"] == "CANCELLED"
    assert tx_cancelled["settlement"]["status"] == "FAILED"
    assert tx_cancelled["settlement"]["failure_reason"] == "Cancelled by admin"

    # Attempt to cancel again (should fail with 409 conflict since it is terminal)
    res_cancel_again = await client.post(f"/api/v1/payments/{tx_id}/cancel")
    assert res_cancel_again.status_code == 409
