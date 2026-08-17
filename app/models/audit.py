import uuid
import enum
from datetime import datetime, timezone
from typing import Any, Dict
from sqlalchemy import String, DateTime, Index, ForeignKey, Enum, BigInteger, Uuid, JSON, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base

class AuditEventType(str, enum.Enum):
    TRANSACTION_CREATED   = "TRANSACTION_CREATED"
    ROUTE_SELECTED        = "ROUTE_SELECTED"
    FX_CONVERTED          = "FX_CONVERTED"
    SETTLEMENT_STARTED    = "SETTLEMENT_STARTED"
    SETTLEMENT_COMPLETED  = "SETTLEMENT_COMPLETED"
    SETTLEMENT_FAILED     = "SETTLEMENT_FAILED"
    TRANSACTION_FAILED    = "TRANSACTION_FAILED"
    TRANSACTION_CANCELLED = "TRANSACTION_CANCELLED"
    TRANSACTION_REJECTED  = "TRANSACTION_REJECTED"

class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[AuditEventType] = mapped_column(
        Enum(AuditEventType, name="audit_event_type", native_enum=True),
        nullable=False
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    # Map 'event_metadata' attribute to the 'metadata' database column to avoid clashes with SQLAlchemy metadata
    event_metadata: Mapped[Dict[str, Any]] = mapped_column(
        "metadata", JSON, nullable=False, default=dict
    )
    actor: Mapped[str] = mapped_column(
        String(64), nullable=False, default="system"
    )

    # Relationships
    transaction = relationship("Transaction", back_populates="audit_logs")

    __table_args__ = (
        Index("idx_audit_transaction", "transaction_id", "timestamp"),
    )
