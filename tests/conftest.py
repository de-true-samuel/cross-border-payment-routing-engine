import pytest
from typing import AsyncGenerator
from decimal import Decimal
from sqlalchemy import StaticPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from httpx import AsyncClient, ASGITransport

from app.database import Base, get_db, settings
import app.database as app_db
from app.main import app
from app.models.route import Route
from app.models.exchange import ExchangeRate

# Override simulation delay settings for testing to ensure instant completion
settings.SETTLEMENT_DELAY_MIN = 0
settings.SETTLEMENT_DELAY_MAX = 0

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

@pytest.fixture
async def test_engine():
    engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    yield engine
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

@pytest.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    async_session_maker = async_sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )
    
    # Monkeypatch the database module session maker to use our test session maker
    original_session_maker = app_db.async_session_maker
    app_db.async_session_maker = async_session_maker

    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.rollback()
            await session.close()
            
    app_db.async_session_maker = original_session_maker

@pytest.fixture
async def client(db_session) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
        
    app.dependency_overrides.clear()

@pytest.fixture
async def seed_data(db_session):
    # Seed USD -> NGN exchange rate
    rate = ExchangeRate(
        from_currency="USD",
        to_currency="NGN",
        rate=Decimal("1600.00000000"),
        spread_percent=Decimal("0.5000")
    )
    db_session.add(rate)

    # Seed US -> NG corridors
    routes = [
        Route(
            name="Bank Transfer Corridor",
            source_country="US",
            destination_country="NG",
            source_currency="USD",
            destination_currency="NGN",
            fee_percent=Decimal("1.5000"),
            fixed_fee=Decimal("0.0000"),
            avg_latency_minutes=45,
            success_rate=Decimal("0.9700"),
            max_amount=Decimal("50000.0000"),
            min_amount=Decimal("1.0000"),
            is_active=True
        ),
        Route(
            name="Stablecoin Corridor",
            source_country="US",
            destination_country="NG",
            source_currency="USD",
            destination_currency="NGN",
            fee_percent=Decimal("0.8000"),
            fixed_fee=Decimal("0.0000"),
            avg_latency_minutes=8,
            success_rate=Decimal("0.9400"),
            max_amount=Decimal("100000.0000"),
            min_amount=Decimal("1.0000"),
            is_active=True
        ),
        Route(
            name="Premium Banking Corridor",
            source_country="US",
            destination_country="NG",
            source_currency="USD",
            destination_currency="NGN",
            fee_percent=Decimal("2.0000"),
            fixed_fee=Decimal("5.0000"),
            avg_latency_minutes=20,
            success_rate=Decimal("0.9900"),
            max_amount=Decimal("250000.0000"),
            min_amount=Decimal("1.0000"),
            is_active=True
        ),
    ]
    db_session.add_all(routes)
    await db_session.commit()
