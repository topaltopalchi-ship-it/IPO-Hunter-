"""Transparent IPO evaluation and order sizing primitives.

This module uses caller-supplied data only. It does not fetch market data
or provide investment advice.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN


class IPODataError(ValueError):
    """Raised when IPO inputs are incomplete or inconsistent."""


@dataclass(frozen=True)
class IPOOffer:
    symbol: str
    offer_price: Decimal
    max_quantity_per_person: int
    minimum_quantity: int = 1

    def __post_init__(self) -> None:
        if not self.symbol.strip():
            raise IPODataError("Symbol is required")
        if self.offer_price <= 0:
            raise IPODataError("Offer price must be positive")
        if self.max_quantity_per_person <= 0 or self.minimum_quantity <= 0:
            raise IPODataError("Quantity limits must be positive")
        if self.minimum_quantity > self.max_quantity_per_person:
            raise IPODataError("Minimum quantity exceeds maximum quantity")


@dataclass(frozen=True)
class IPOAssessment:
    """A transparent, rule-based summary; not a prediction of returns."""

    data_completeness: Decimal
    valuation_score: Decimal | None
    liquidity_score: Decimal | None
    risk_flags: tuple[str, ...]

    @property
    def readiness(self) -> str:
        if self.data_completeness < Decimal("1"):
            return "insufficient_data"
        if self.risk_flags:
            return "review_required"
        return "ready_for_human_review"


def calculate_order_quantity(
    offer: IPOOffer,
    available_capital: Decimal,
    user_capital_limit: Decimal,
) -> int:
    """Return affordable whole shares, capped by IPO and user limits."""
    if available_capital < 0 or user_capital_limit < 0:
        raise IPODataError("Capital values cannot be negative")
    budget = min(available_capital, user_capital_limit)
    affordable = int((budget / offer.offer_price).to_integral_value(rounding=ROUND_DOWN))
    quantity = min(affordable, offer.max_quantity_per_person)
    if quantity < offer.minimum_quantity:
        return 0
    return quantity


def estimate_order_value(offer: IPOOffer, quantity: int) -> Decimal:
    if quantity < 0 or quantity > offer.max_quantity_per_person:
        raise IPODataError("Quantity is outside the IPO limits")
    return offer.offer_price * quantity
