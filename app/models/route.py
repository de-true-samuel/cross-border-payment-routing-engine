import uuid
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import String, Numeric, Integer, Boolean, DateTime, Index, CheckConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base

class Route(Base):
    __tablename__ = "routes"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    source_country: Mapped[str] = mapped_column(String(2), nullable=False)
    destination_country: Mapped[str] = mapped_column(String(2), nullable=False)
    source_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    destination_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    
    fee_percent: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False
    )
    fixed_fee: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), nullable=False, default=Decimal("0.0000")
    )
    avg_latency_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False
    )
    success_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), nullable=False
    )
    max_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), nullable=False
    )
    min_amount: Mapped[Decimal] = mapped_column(
        Numeric(18, 4), nullable=False, default=Decimal("1.0000")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        Index("idx_routes_corridor", "source_country", "destination_country", "is_active"),
        CheckConstraint("fee_percent >= 0", name="chk_routes_fee_percent"),
        CheckConstraint("fixed_fee >= 0", name="chk_routes_fixed_fee"),
        CheckConstraint("avg_latency_minutes > 0", name="chk_routes_avg_latency"),
        CheckConstraint("success_rate > 0 AND success_rate <= 1", name="chk_routes_success_rate"),
        CheckConstraint("max_amount > 0", name="chk_routes_max_amount"),
        CheckConstraint("min_amount > 0", name="chk_routes_min_amount"),
    )
