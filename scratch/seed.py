import asyncio
from decimal import Decimal
from sqlalchemy import select
from app.database import async_session_maker, engine
from app.models.exchange import ExchangeRate
from app.models.route import Route

async def seed():
    print("Seeding database...")
    async with async_session_maker() as session:
        # 1. Seed USD -> NGN exchange rate
        stmt_rate = select(ExchangeRate).where(
            ExchangeRate.from_currency == "USD",
            ExchangeRate.to_currency == "NGN"
        )
        res_rate = await session.execute(stmt_rate)
        rate_exists = res_rate.scalar_one_or_none()
        
        if not rate_exists:
            rate = ExchangeRate(
                from_currency="USD",
                to_currency="NGN",
                rate=Decimal("1600.00000000"),
                spread_percent=Decimal("0.5000")
            )
            session.add(rate)
            print("Added USD -> NGN exchange rate.")
        else:
            print("USD -> NGN exchange rate already exists.")

        # 2. Seed routes
        routes = [
            {
                "name": "Bank Transfer Corridor",
                "source_country": "US",
                "destination_country": "NG",
                "source_currency": "USD",
                "destination_currency": "NGN",
                "fee_percent": Decimal("1.5000"),
                "fixed_fee": Decimal("0.0000"),
                "avg_latency_minutes": 45,
                "success_rate": Decimal("0.9700"),
                "max_amount": Decimal("50000.0000"),
                "min_amount": Decimal("1.0000"),
                "is_active": True
            },
            {
                "name": "Stablecoin Corridor",
                "source_country": "US",
                "destination_country": "NG",
                "source_currency": "USD",
                "destination_currency": "NGN",
                "fee_percent": Decimal("0.8000"),
                "fixed_fee": Decimal("0.0000"),
                "avg_latency_minutes": 8,
                "success_rate": Decimal("0.9400"),
                "max_amount": Decimal("100000.0000"),
                "min_amount": Decimal("1.0000"),
                "is_active": True
            },
            {
                "name": "Premium Banking Corridor",
                "source_country": "US",
                "destination_country": "NG",
                "source_currency": "USD",
                "destination_currency": "NGN",
                "fee_percent": Decimal("2.0000"),
                "fixed_fee": Decimal("5.0000"),
                "avg_latency_minutes": 20,
                "success_rate": Decimal("0.9900"),
                "max_amount": Decimal("250000.0000"),
                "min_amount": Decimal("1.0000"),
                "is_active": True
            }
        ]
        
        for r_data in routes:
            stmt_route = select(Route).where(Route.name == r_data["name"])
            res_route = await session.execute(stmt_route)
            route_exists = res_route.scalar_one_or_none()
            
            if not route_exists:
                route = Route(**r_data)
                session.add(route)
                print(f"Added route: {r_data['name']}")
            else:
                print(f"Route already exists: {r_data['name']}")

        await session.commit()
    print("Database seeding completed.")

if __name__ == "__main__":
    asyncio.run(seed())
