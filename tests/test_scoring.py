import pytest
from decimal import Decimal
import uuid
from hypothesis import given, strategies as st
from app.services.scoring import ScoringEngine
from app.models.route import Route

def test_normalization_values():
    # Latency normalization checks
    assert ScoringEngine.normalize_latency(1) == 100.0 - (1 / 120.0) * 100.0
    assert ScoringEngine.normalize_latency(120) == 0.0
    assert ScoringEngine.normalize_latency(150) == 0.0

    # Success normalization checks
    assert ScoringEngine.normalize_success(Decimal("0.95")) == 95.0
    assert ScoringEngine.normalize_success(Decimal("1.00")) == 100.0

    # Cost normalization checks
    # Cap is 5% of amount.
    # amount = 1000, 5% is 50.
    # fee = 0 -> 100
    assert ScoringEngine.normalize_cost(Decimal("0"), Decimal("1000")) == 100.0
    # fee = 50 -> 0
    assert ScoringEngine.normalize_cost(Decimal("50"), Decimal("1000")) == 0.0
    # fee = 100 -> 0 (clamped)
    assert ScoringEngine.normalize_cost(Decimal("100"), Decimal("1000")) == 0.0
    # fee = 25 -> 50
    assert ScoringEngine.normalize_cost(Decimal("25"), Decimal("1000")) == 50.0

@given(
    fee=st.decimals(min_value=0, max_value=10000, places=4),
    amount=st.decimals(min_value=1, max_value=100000, places=4),
    success_rate=st.decimals(min_value=0, max_value=1, places=4),
    latency=st.integers(min_value=1, max_value=10000)
)
def test_normalization_bounds_hypothesis(fee, amount, success_rate, latency):
    if fee > amount:
        return
    
    cost_score = ScoringEngine.normalize_cost(fee, amount)
    success_score = ScoringEngine.normalize_success(success_rate)
    latency_score = ScoringEngine.normalize_latency(latency)
    
    assert 0.0 <= cost_score <= 100.0
    assert 0.0 <= success_score <= 100.0
    assert 0.0 <= latency_score <= 100.0

    score = ScoringEngine.calculate_score(fee, amount, success_rate, latency)
    assert 0.0 <= score <= 100.0

def test_tie_breakers():
    # Setup candidate routes
    r1 = Route(id=uuid.UUID("11111111-1111-1111-1111-111111111111"), name="Route 1", avg_latency_minutes=10)
    r2 = Route(id=uuid.UUID("22222222-2222-2222-2222-222222222222"), name="Route 2", avg_latency_minutes=20)
    r3 = Route(id=uuid.UUID("33333333-3333-3333-3333-333333333333"), name="Route 3", avg_latency_minutes=10)

    # Tie on score (80.0), check lowest fee wins
    candidates = [(r1, Decimal("10"), 80.0), (r2, Decimal("5"), 80.0)]
    best, best_fee, best_score = ScoringEngine.select_best_route(candidates)
    assert best.id == r2.id

    # Tie on score (80.0) and fee (5.0), check lowest latency wins
    candidates = [(r2, Decimal("5"), 80.0), (r3, Decimal("5"), 80.0)]
    best, best_fee, best_score = ScoringEngine.select_best_route(candidates)
    assert best.id == r3.id

    # Tie on score (80.0), fee (5.0), latency (10), check UUID tie-breaker
    candidates = [(r3, Decimal("5"), 80.0), (r1, Decimal("5"), 80.0)]
    best, best_fee, best_score = ScoringEngine.select_best_route(candidates)
    assert best.id == r1.id
