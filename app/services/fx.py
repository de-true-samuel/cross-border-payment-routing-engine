from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.exchange import ExchangeRate
from app.services.exceptions import ExchangeRateNotFoundError

class FXEngine:
    @staticmethod
    async def convert(
        session: AsyncSession,
        amount: Decimal,
        from_ccy: str,
        to_ccy: str
    ) -> tuple[Decimal, Decimal]:
        """
        Converts amount from from_ccy to to_ccy.
        Returns (converted_amount, applied_rate)
        applied_rate = mid_rate * (1 + spread_percent/100)
        """
        from_ccy = from_ccy.upper().strip()
        to_ccy = to_ccy.upper().strip()

        # Same currency fallback
        if from_ccy == to_ccy:
            return amount, Decimal("1.00000000")

        stmt = select(ExchangeRate).where(
            ExchangeRate.from_currency == from_ccy,
            ExchangeRate.to_currency == to_ccy
        )
        result = await session.execute(stmt)
        rate_row = result.scalar_one_or_none()

        if not rate_row:
            raise ExchangeRateNotFoundError(
                f"No exchange rate found from {from_ccy} to {to_ccy}"
            )

        applied_rate = rate_row.rate * (Decimal("1") + rate_row.spread_percent / Decimal("100"))
        converted = (amount * applied_rate).quantize(Decimal("0.0001"))
        
        return converted, applied_rate.quantize(Decimal("0.00000001"))
