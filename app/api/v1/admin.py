from datetime import datetime, timezone
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.exchange import ExchangeRate
from app.schemas.payment import ExchangeRateUpsertRequest, ExchangeRateResponse

router = APIRouter(prefix="/admin", tags=["admin"])

@router.put("/exchange-rates", response_model=ExchangeRateResponse)
async def upsert_exchange_rate(
    request: ExchangeRateUpsertRequest,
    db: AsyncSession = Depends(get_db)
):
    from_ccy = request.from_currency.upper().strip()
    to_ccy = request.to_currency.upper().strip()
    
    # Query if existing pair exists
    stmt = select(ExchangeRate).where(
        ExchangeRate.from_currency == from_ccy,
        ExchangeRate.to_currency == to_ccy
    )
    res = await db.execute(stmt)
    rate_row = res.scalar_one_or_none()
    
    if rate_row:
        # Update existing
        rate_row.rate = request.rate
        rate_row.spread_percent = request.spread_percent
        rate_row.effective_at = datetime.now(timezone.utc)
    else:
        # Create new
        rate_row = ExchangeRate(
            from_currency=from_ccy,
            to_currency=to_ccy,
            rate=request.rate,
            spread_percent=request.spread_percent,
            effective_at=datetime.now(timezone.utc)
        )
        db.add(rate_row)
        
    await db.commit()
    await db.refresh(rate_row)
    return rate_row
