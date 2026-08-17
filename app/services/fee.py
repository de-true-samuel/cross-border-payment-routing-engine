from decimal import Decimal
from app.models.route import Route

class FeeEngine:
    @staticmethod
    def calculate_fee(route: Route, amount: Decimal) -> Decimal:
        """
        Calculates the total fee for a route in source currency.
        Fee = (amount * fee_percent / 100) + fixed_fee
        """
        percent_fee = amount * (route.fee_percent / Decimal("100"))
        total = percent_fee + route.fixed_fee
        return total.quantize(Decimal("0.0001"))
