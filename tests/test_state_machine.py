import pytest
from app.models.transaction import TransactionStatus
from app.services.payment import PaymentService
from app.services.exceptions import InvalidStateTransitionError

def test_valid_state_transitions():
    # Valid transitions from CREATED
    PaymentService.validate_transition(TransactionStatus.CREATED, TransactionStatus.ROUTE_SELECTED)
    PaymentService.validate_transition(TransactionStatus.CREATED, TransactionStatus.REJECTED)
    PaymentService.validate_transition(TransactionStatus.CREATED, TransactionStatus.CANCELLED)

    # Valid transitions from ROUTE_SELECTED
    PaymentService.validate_transition(TransactionStatus.ROUTE_SELECTED, TransactionStatus.FX_CONVERTED)
    PaymentService.validate_transition(TransactionStatus.ROUTE_SELECTED, TransactionStatus.CANCELLED)

    # Valid transitions from FX_CONVERTED
    PaymentService.validate_transition(TransactionStatus.FX_CONVERTED, TransactionStatus.SETTLING)
    PaymentService.validate_transition(TransactionStatus.FX_CONVERTED, TransactionStatus.CANCELLED)

    # Valid transitions from SETTLING
    PaymentService.validate_transition(TransactionStatus.SETTLING, TransactionStatus.COMPLETED)
    PaymentService.validate_transition(TransactionStatus.SETTLING, TransactionStatus.FAILED)
    PaymentService.validate_transition(TransactionStatus.SETTLING, TransactionStatus.CANCELLED)

def test_invalid_state_transitions():
    # Prohibited shortcuts
    with pytest.raises(InvalidStateTransitionError):
        PaymentService.validate_transition(TransactionStatus.CREATED, TransactionStatus.COMPLETED)
        
    with pytest.raises(InvalidStateTransitionError):
        PaymentService.validate_transition(TransactionStatus.ROUTE_SELECTED, TransactionStatus.SETTLING)
        
    with pytest.raises(InvalidStateTransitionError):
        PaymentService.validate_transition(TransactionStatus.FX_CONVERTED, TransactionStatus.COMPLETED)
        
    # Post-terminal transitions must fail
    with pytest.raises(InvalidStateTransitionError):
        PaymentService.validate_transition(TransactionStatus.COMPLETED, TransactionStatus.CANCELLED)
        
    with pytest.raises(InvalidStateTransitionError):
        PaymentService.validate_transition(TransactionStatus.FAILED, TransactionStatus.SETTLING)
        
    with pytest.raises(InvalidStateTransitionError):
        PaymentService.validate_transition(TransactionStatus.CANCELLED, TransactionStatus.CREATED)

    with pytest.raises(InvalidStateTransitionError):
        PaymentService.validate_transition(TransactionStatus.REJECTED, TransactionStatus.ROUTE_SELECTED)
