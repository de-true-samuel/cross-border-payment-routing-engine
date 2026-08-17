import uuid
from decimal import Decimal
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.models.transaction import TransactionStatus
from app.models.settlement import SettlementStatus

class PaymentCreateRequest(BaseModel):
    source_country: str = Field(..., min_length=2, max_length=2, description="ISO 3166-1 alpha-2")
    destination_country: str = Field(..., min_length=2, max_length=2, description="ISO 3166-1 alpha-2")
    source_currency: str = Field(..., min_length=3, max_length=3, description="ISO 4217")
    destination_currency: str = Field(..., min_length=3, max_length=3, description="ISO 4217")
    amount: Decimal = Field(..., gt=0, max_digits=18, decimal_places=4)
    idempotency_key: Optional[str] = Field(None, max_length=128)

class RouteResponse(BaseModel):
    id: uuid.UUID
    name: str
    source_country: str
    destination_country: str
    source_currency: str
    destination_currency: str
    fee_percent: Decimal
    fixed_fee: Decimal
    avg_latency_minutes: int
    success_rate: Decimal
    max_amount: Decimal
    min_amount: Decimal
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

class SettlementResponse(BaseModel):
    id: uuid.UUID
    transaction_id: uuid.UUID
    route_id: uuid.UUID
    status: SettlementStatus
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    failure_reason: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}

class TransactionResponse(BaseModel):
    id: uuid.UUID
    idempotency_key: Optional[str] = None
    source_country: str
    destination_country: str
    source_currency: str
    destination_currency: str
    amount: Decimal
    selected_route_id: Optional[uuid.UUID] = None
    fee_amount: Optional[Decimal] = None
    fx_rate_applied: Optional[Decimal] = None
    converted_amount: Optional[Decimal] = None
    score: Optional[Decimal] = None
    status: TransactionStatus
    failure_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    selected_route: Optional[RouteResponse] = None
    settlement: Optional[SettlementResponse] = None

    model_config = {"from_attributes": True}

class ExchangeRateUpsertRequest(BaseModel):
    from_currency: str = Field(..., min_length=3, max_length=3)
    to_currency: str = Field(..., min_length=3, max_length=3)
    rate: Decimal = Field(..., gt=0, max_digits=18, decimal_places=8)
    spread_percent: Decimal = Field(Decimal("0.5000"), ge=0, max_digits=8, decimal_places=4)

class ExchangeRateResponse(BaseModel):
    id: uuid.UUID
    from_currency: str
    to_currency: str
    rate: Decimal
    spread_percent: Decimal
    effective_at: datetime

    model_config = {"from_attributes": True}
