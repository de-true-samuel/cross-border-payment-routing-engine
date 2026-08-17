class DomainError(Exception):
    """Base domain exception."""
    pass

class NoEligibleRoutesError(DomainError):
    """Raised when no routes match the corridor and amount limits."""
    pass

class InvalidStateTransitionError(DomainError):
    """Raised when trying to transition a transaction into an invalid state."""
    pass

class IdempotencyConflictError(DomainError):
    """Raised when an idempotency key is reused but with a different request body."""
    pass

class ExchangeRateNotFoundError(DomainError):
    """Raised when no exchange rate is found for a required currency pair."""
    pass
