import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.transaction import Transaction, TransactionStatus
from app.models.settlement import Settlement, SettlementStatus
from app.models.audit import AuditLog, AuditEventType
from app.models.route import Route
from app.services.fx import FXEngine
from app.services.fee import FeeEngine
from app.services.scoring import ScoringEngine
from app.services.settlement import SettlementSimulator
from app.services.exceptions import (
    NoEligibleRoutesError,
    InvalidStateTransitionError,
    IdempotencyConflictError,
    ExchangeRateNotFoundError
)

class PaymentService:
    @staticmethod
    def validate_transition(from_status: TransactionStatus, to_status: TransactionStatus) -> None:
        """
        Validates whether a transaction is allowed to transition between states.
        Raises InvalidStateTransitionError if the transition is prohibited.
        """
        allowed = {
            TransactionStatus.CREATED: {TransactionStatus.ROUTE_SELECTED, TransactionStatus.REJECTED, TransactionStatus.CANCELLED},
            TransactionStatus.ROUTE_SELECTED: {TransactionStatus.FX_CONVERTED, TransactionStatus.CANCELLED},
            TransactionStatus.FX_CONVERTED: {TransactionStatus.SETTLING, TransactionStatus.CANCELLED},
            TransactionStatus.SETTLING: {TransactionStatus.COMPLETED, TransactionStatus.FAILED, TransactionStatus.CANCELLED},
            TransactionStatus.COMPLETED: set(),
            TransactionStatus.FAILED: set(),
            TransactionStatus.CANCELLED: set(),
            TransactionStatus.REJECTED: set(),
        }
        # Terminal states cannot be transitioned from
        if from_status in {TransactionStatus.COMPLETED, TransactionStatus.FAILED, TransactionStatus.CANCELLED, TransactionStatus.REJECTED}:
            raise InvalidStateTransitionError(f"Cannot transition from terminal state {from_status.value}")
            
        # Self transitions are ignored / no-op
        if from_status == to_status:
            return
            
        if to_status not in allowed.get(from_status, set()):
            raise InvalidStateTransitionError(f"Cannot transition from {from_status.value} to {to_status.value}")

    @classmethod
    async def create_payment(
        cls,
        session: AsyncSession,
        source_country: str,
        destination_country: str,
        source_currency: str,
        destination_currency: str,
        amount: Decimal,
        idempotency_key: Optional[str] = None
    ) -> tuple[Transaction, bool]:
        """
        Orchestrates payment request validation, route discovery, conversion,
        scoring, selection, and simulated settlement kickoff.
        """
        # Clean inputs
        source_country = source_country.upper().strip()
        destination_country = destination_country.upper().strip()
        source_currency = source_currency.upper().strip()
        destination_currency = destination_currency.upper().strip()

        # 1. Idempotency Check
        if idempotency_key:
            stmt = (
                select(Transaction)
                .options(joinedload(Transaction.selected_route), joinedload(Transaction.settlement))
                .where(Transaction.idempotency_key == idempotency_key)
            )
            res = await session.execute(stmt)
            existing_tx = res.scalar_one_or_none()
            if existing_tx:
                if (
                    existing_tx.source_country != source_country or
                    existing_tx.destination_country != destination_country or
                    existing_tx.source_currency != source_currency or
                    existing_tx.destination_currency != destination_currency or
                    existing_tx.amount != amount
                ):
                    raise IdempotencyConflictError("Idempotency key already used with different payload")
                return existing_tx, False

        # 2. Create Transaction in CREATED state
        transaction = Transaction(
            idempotency_key=idempotency_key,
            source_country=source_country,
            destination_country=destination_country,
            source_currency=source_currency,
            destination_currency=destination_currency,
            amount=amount,
            status=TransactionStatus.CREATED
        )
        session.add(transaction)
        await session.flush()

        audit_created = AuditLog(
            transaction_id=transaction.id,
            event_type=AuditEventType.TRANSACTION_CREATED,
            event_metadata={
                "amount": str(amount),
                "source_currency": source_currency,
                "destination_currency": destination_currency
            }
        )
        session.add(audit_created)
        await session.commit() # Persist the CREATED transaction block

        try:
            # 3. Discover routes
            routes_stmt = select(Route).where(
                Route.source_country == source_country,
                Route.destination_country == destination_country,
                Route.is_active == True,
                Route.min_amount <= amount,
                Route.max_amount >= amount
            )
            routes_res = await session.execute(routes_stmt)
            eligible_routes = routes_res.scalars().all()

            if not eligible_routes:
                raise NoEligibleRoutesError(
                    f"No eligible routes for corridor {source_country}→{destination_country} amount {amount}"
                )

            # 4. FX Conversion
            converted_amount, applied_rate = await FXEngine.convert(
                session, amount, source_currency, destination_currency
            )

            # 5. Fee Calculation & Scoring
            candidates = []
            for r in eligible_routes:
                fee = FeeEngine.calculate_fee(r, amount)
                score = ScoringEngine.calculate_score(
                    fee=fee,
                    amount=amount,
                    success_rate=r.success_rate,
                    latency_minutes=r.avg_latency_minutes
                )
                candidates.append((r, fee, score))

            # 6. Select Best Route
            best_route, fee_amount, route_score = ScoringEngine.select_best_route(candidates)

            # Compile candidates for audit logging
            candidates_metadata = [
                {
                    "route_id": str(c[0].id),
                    "name": c[0].name,
                    "fee": str(c[1]),
                    "score": c[2]
                }
                for c in candidates
            ]

            # 7. Transition to ROUTE_SELECTED
            cls.validate_transition(transaction.status, TransactionStatus.ROUTE_SELECTED)
            transaction.status = TransactionStatus.ROUTE_SELECTED
            transaction.selected_route_id = best_route.id
            transaction.fee_amount = fee_amount
            transaction.score = Decimal(str(route_score))
            
            audit_route = AuditLog(
                transaction_id=transaction.id,
                event_type=AuditEventType.ROUTE_SELECTED,
                event_metadata={
                    "selected_route_id": str(best_route.id),
                    "selected_score": route_score,
                    "candidates": candidates_metadata
                }
            )
            session.add(audit_route)
            await session.flush()

            # Transition to FX_CONVERTED
            cls.validate_transition(transaction.status, TransactionStatus.FX_CONVERTED)
            transaction.status = TransactionStatus.FX_CONVERTED
            transaction.fx_rate_applied = applied_rate
            transaction.converted_amount = converted_amount

            audit_fx = AuditLog(
                transaction_id=transaction.id,
                event_type=AuditEventType.FX_CONVERTED,
                event_metadata={
                    "rate": str(applied_rate),
                    "converted_amount": str(converted_amount)
                }
            )
            session.add(audit_fx)
            await session.flush()

            # Transition to SETTLING
            cls.validate_transition(transaction.status, TransactionStatus.SETTLING)
            transaction.status = TransactionStatus.SETTLING

            # Create Settlement row
            settlement = Settlement(
                transaction_id=transaction.id,
                route_id=best_route.id,
                status=SettlementStatus.PENDING,
                started_at=datetime.now(timezone.utc)
            )
            session.add(settlement)

            audit_settlement = AuditLog(
                transaction_id=transaction.id,
                event_type=AuditEventType.SETTLEMENT_STARTED,
                event_metadata={
                    "route_id": str(best_route.id),
                    "expected_success_rate": str(best_route.success_rate)
                }
            )
            session.add(audit_settlement)
            
            await session.commit()

            # Trigger simulator background task
            SettlementSimulator.start_settlement_simulation(
                transaction_id=transaction.id,
                route_id=best_route.id,
                success_rate=best_route.success_rate
            )

            # Eager load relationships for returning to client
            stmt_reload = (
                select(Transaction)
                .options(joinedload(Transaction.selected_route), joinedload(Transaction.settlement))
                .where(Transaction.id == transaction.id)
            )
            res_reload = await session.execute(stmt_reload)
            return res_reload.scalar_one(), True

        except (NoEligibleRoutesError, ExchangeRateNotFoundError) as e:
            # Transition to REJECTED on route or rate failure
            cls.validate_transition(transaction.status, TransactionStatus.REJECTED)
            transaction.status = TransactionStatus.REJECTED
            transaction.failure_reason = str(e)

            audit_rejected = AuditLog(
                transaction_id=transaction.id,
                event_type=AuditEventType.TRANSACTION_REJECTED,
                event_metadata={"reason": str(e)}
            )
            session.add(audit_rejected)
            await session.commit()
            raise e

    @classmethod
    async def cancel_payment(cls, session: AsyncSession, transaction_id: uuid.UUID) -> Transaction:
        """
        Cancels an active transaction if it is in a non-terminal state.
        Also marks its settlement as failed.
        """
        stmt = (
            select(Transaction)
            .options(joinedload(Transaction.selected_route), joinedload(Transaction.settlement))
            .where(Transaction.id == transaction_id)
        )
        res = await session.execute(stmt)
        transaction = res.scalar_one_or_none()

        if not transaction:
            raise ValueError("Transaction not found")

        # Perform transition validation (will raise if terminal)
        cls.validate_transition(transaction.status, TransactionStatus.CANCELLED)

        transaction.status = TransactionStatus.CANCELLED
        transaction.completed_at = datetime.now(timezone.utc)

        if transaction.settlement:
            transaction.settlement.status = SettlementStatus.FAILED
            transaction.settlement.completed_at = datetime.now(timezone.utc)
            transaction.settlement.failure_reason = "Cancelled by admin"

        audit_cancel = AuditLog(
            transaction_id=transaction.id,
            event_type=AuditEventType.TRANSACTION_CANCELLED,
            event_metadata={"reason": "Cancelled by admin"}
        )
        session.add(audit_cancel)
        await session.commit()
        
        # Reload relationships
        stmt_reload = (
            select(Transaction)
            .options(joinedload(Transaction.selected_route), joinedload(Transaction.settlement))
            .where(Transaction.id == transaction.id)
        )
        res_reload = await session.execute(stmt_reload)
        return res_reload.scalar_one()
