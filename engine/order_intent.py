"""Validated order drafts; this module never submits live orders."""

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum


class OrderValidationError(ValueError):
    """Raised when an order draft violates configured risk limits."""


class OrderStatus(str, Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    SIMULATED = "simulated"
    SUBMISSION_UNKNOWN = "submission_unknown"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


@dataclass(frozen=True)
class RiskLimits:
    max_capital: Decimal
    max_quantity: int
    min_price: Decimal
    max_price: Decimal

    def __post_init__(self) -> None:
        if self.max_capital <= 0 or self.max_quantity <= 0:
            raise OrderValidationError("Capital and quantity limits must be positive")
        if self.min_price <= 0 or self.max_price < self.min_price:
            raise OrderValidationError("Invalid price range")


@dataclass(frozen=True)
class OrderIntent:
    intent_id: str
    symbol: str
    quantity: int
    limit_price: Decimal
    status: OrderStatus = OrderStatus.DRAFT

    @property
    def estimated_value(self) -> Decimal:
        return self.limit_price * self.quantity

    def validate(self, limits: RiskLimits, buying_power: Decimal) -> None:
        if not self.intent_id.strip() or not self.symbol.strip():
            raise OrderValidationError("Intent ID and symbol are required")
        if self.quantity <= 0 or self.quantity > limits.max_quantity:
            raise OrderValidationError("Quantity is outside configured limits")
        if not (limits.min_price <= self.limit_price <= limits.max_price):
            raise OrderValidationError("Limit price is outside configured limits")
        if self.estimated_value > limits.max_capital:
            raise OrderValidationError("Order exceeds the configured capital limit")
        if buying_power < 0 or self.estimated_value > buying_power:
            raise OrderValidationError("Insufficient or invalid buying power")
        if self.status is not OrderStatus.DRAFT:
            raise OrderValidationError("Only draft intents can be validated for approval")


class IntentRegistry:
    """In-memory duplicate guard for simulation and tests, not production storage."""

    def __init__(self) -> None:
        self._intents: dict[str, OrderIntent] = {}

    def add(self, intent: OrderIntent) -> None:
        if intent.intent_id in self._intents:
            raise OrderValidationError("Duplicate order intent ID")
        self._intents[intent.intent_id] = intent

    def get(self, intent_id: str) -> OrderIntent | None:
        return self._intents.get(intent_id)
