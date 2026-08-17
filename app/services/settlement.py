import asyncio
import random
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import select
import app.database as app_db
from app.models.transaction import Transaction, TransactionStatus
from app.models.settlement import Settlement, SettlementStatus
from app.models.audit import AuditLog, AuditEventType

class SettlementSimulator:
    @staticmethod
    def start_settlement_simulation(transaction_id: uuid.UUID, route_id: uuid.UUID, success_rate: Decimal) -> None:
        """
        Schedules the background settlement simulation task.
        This is fire-and-forget from the API perspective.
        """
        asyncio.create_task(
            SettlementSimulator.simulate_settlement(transaction_id, route_id, success_rate)
        )

    @staticmethod
    async def simulate_settlement(transaction_id: uuid.UUID, route_id: uuid.UUID, success_rate: Decimal) -> None:
        """
        Background task executing simulated settlement progression.
        Sleeps a configurable random duration, performs a uniform random draw,
        and transitions the transaction/settlement to COMPLETED or FAILED.
        """
        delay = random.uniform(app_db.settings.SETTLEMENT_DELAY_MIN, app_db.settings.SETTLEMENT_DELAY_MAX)
        await asyncio.sleep(delay)

        async with app_db.async_session_maker() as session:
            try:
                # Retrieve transaction
                tx_stmt = select(Transaction).where(Transaction.id == transaction_id)
                tx_res = await session.execute(tx_stmt)
                transaction = tx_res.scalar_one_or_none()

                # Retrieve settlement
                settlement_stmt = select(Settlement).where(Settlement.transaction_id == transaction_id)
                settlement_res = await session.execute(settlement_stmt)
                settlement = settlement_res.scalar_one_or_none()

                if not transaction or not settlement:
                    return

                # If transaction moved to terminal state (e.g. cancelled by admin), stop simulation
                if transaction.status in (TransactionStatus.CANCELLED, TransactionStatus.COMPLETED, TransactionStatus.FAILED):
                    return

                # Move settlement to SETTLING/PROCESSING
                settlement.status = SettlementStatus.SETTLING
                await session.flush()

                # Draw a random number [0, 1)
                draw = random.random()
                success = Decimal(str(draw)) < success_rate

                if success:
                    transaction.status = TransactionStatus.COMPLETED
                    transaction.completed_at = datetime.now(timezone.utc)
                    
                    settlement.status = SettlementStatus.COMPLETED
                    settlement.completed_at = datetime.now(timezone.utc)

                    # Emit audit log
                    audit_log = AuditLog(
                        transaction_id=transaction.id,
                        event_type=AuditEventType.SETTLEMENT_COMPLETED,
                        event_metadata={
                            "success": True,
                            "draw": float(draw),
                            "success_rate": float(success_rate)
                        }
                    )
                    session.add(audit_log)
                else:
                    reason = "Simulated settlement failure"
                    transaction.status = TransactionStatus.FAILED
                    transaction.failure_reason = reason
                    
                    settlement.status = SettlementStatus.FAILED
                    settlement.completed_at = datetime.now(timezone.utc)
                    settlement.failure_reason = reason

                    # Emit audit logs
                    audit_log_settlement = AuditLog(
                        transaction_id=transaction.id,
                        event_type=AuditEventType.SETTLEMENT_FAILED,
                        event_metadata={
                            "success": False,
                            "draw": float(draw),
                            "success_rate": float(success_rate),
                            "reason": reason
                        }
                    )
                    audit_log_tx = AuditLog(
                        transaction_id=transaction.id,
                        event_type=AuditEventType.TRANSACTION_FAILED,
                        event_metadata={
                            "reason": reason
                        }
                    )
                    session.add_all([audit_log_settlement, audit_log_tx])

                await session.commit()

            except Exception as e:
                import traceback
                traceback.print_exc()
                await session.rollback()
                raise
