import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status, Response
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.transaction import Transaction, TransactionStatus
from app.schemas.payment import PaymentCreateRequest, TransactionResponse
from app.services.payment import PaymentService
from app.services.exceptions import (
    NoEligibleRoutesError,
    ExchangeRateNotFoundError,
    IdempotencyConflictError,
    InvalidStateTransitionError
)

router = APIRouter(prefix="/payments", tags=["payments"])

@router.post("", response_model=TransactionResponse)
async def create_payment(
    request: PaymentCreateRequest,
    response: Response,
    db: AsyncSession = Depends(get_db)
):
    try:
        transaction, is_created = await PaymentService.create_payment(
            session=db,
            source_country=request.source_country,
            destination_country=request.destination_country,
            source_currency=request.source_currency,
            destination_currency=request.destination_currency,
            amount=request.amount,
            idempotency_key=request.idempotency_key
        )
        if is_created:
            response.status_code = status.HTTP_201_CREATED
        else:
            response.status_code = status.HTTP_200_OK
        return transaction
    except IdempotencyConflictError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except InvalidStateTransitionError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except (NoEligibleRoutesError, ExchangeRateNotFoundError) as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))

@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_payment(
    transaction_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(Transaction)
        .options(joinedload(Transaction.selected_route), joinedload(Transaction.settlement))
        .where(Transaction.id == transaction_id)
    )
    res = await db.execute(stmt)
    transaction = res.scalar_one_or_none()
    
    if not transaction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment transaction not found")
    
    return transaction

@router.get("", response_model=List[TransactionResponse])
async def list_payments(
    status_filter: Optional[TransactionStatus] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    stmt = (
        select(Transaction)
        .options(joinedload(Transaction.selected_route), joinedload(Transaction.settlement))
        .order_by(Transaction.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if status_filter:
        stmt = stmt.where(Transaction.status == status_filter)
        
    res = await db.execute(stmt)
    return res.scalars().all()

@router.post("/{transaction_id}/cancel", response_model=TransactionResponse)
async def cancel_payment(
    transaction_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    try:
        transaction = await PaymentService.cancel_payment(db, transaction_id)
        return transaction
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidStateTransitionError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
