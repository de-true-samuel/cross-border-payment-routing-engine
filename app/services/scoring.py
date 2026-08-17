from decimal import Decimal
import uuid
from app.models.route import Route

class ScoringEngine:
    COST_WEIGHT = 0.40
    SUCCESS_WEIGHT = 0.35
    LATENCY_WEIGHT = 0.25

    @staticmethod
    def normalize_cost(fee: Decimal, amount: Decimal) -> float:
        """Lower fee is better. Cap at 5% of amount for scaling."""
        if amount <= 0:
            return 0.0
        fee_ratio = float(fee / amount)
        # 0% fee -> 100, 5% fee -> 0, linear, clamped
        score = max(0.0, 100.0 - (fee_ratio / 0.05) * 100.0)
        return min(100.0, score)

    @staticmethod
    def normalize_success(success_rate: Decimal) -> float:
        score = float(success_rate) * 100.0
        return min(100.0, max(0.0, score))

    @staticmethod
    def normalize_latency(latency_minutes: int) -> float:
        """Lower latency is better. 1 min -> 100, 120 min -> 0, linear, clamped."""
        score = max(0.0, 100.0 - (latency_minutes / 120.0) * 100.0)
        return min(100.0, score)

    @classmethod
    def calculate_score(cls, fee: Decimal, amount: Decimal, success_rate: Decimal, latency_minutes: int) -> float:
        cost_score = cls.normalize_cost(fee, amount)
        success_score = cls.normalize_success(success_rate)
        latency_score = cls.normalize_latency(latency_minutes)
        
        final_score = (
            cost_score * cls.COST_WEIGHT +
            success_score * cls.SUCCESS_WEIGHT +
            latency_score * cls.LATENCY_WEIGHT
        )
        return round(final_score, 4)

    @classmethod
    def select_best_route(cls, routes_with_fees: list[tuple[Route, Decimal, float]]) -> tuple[Route, Decimal, float]:
        """
        Expects a list of tuples: (Route, fee_amount, score)
        Selection rules:
        1. Highest score wins.
        2. Tie -> lowest fee wins.
        3. Still tied -> lowest latency wins.
        4. Still tied -> lowest route UUID (stable).
        """
        if not routes_with_fees:
            raise ValueError("No routes provided for selection")

        def sort_key(item):
            route, fee, score = item
            return (
                -float(score), 
                float(fee), 
                int(route.avg_latency_minutes), 
                str(route.id)
            )

        sorted_routes = sorted(routes_with_fees, key=sort_key)
        return sorted_routes[0]
