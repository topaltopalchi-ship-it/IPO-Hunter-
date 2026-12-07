"""In-memory paper-trading simulator; never sends broker requests."""
from dataclasses import dataclass
from decimal import Decimal
from engine.order_intent import OrderIntent, OrderStatus, OrderValidationError, RiskLimits


@dataclass(frozen=True)
class SimulatedFill:
    intent_id: str
    symbol: str
    quantity: int
    price: Decimal
    total_value: Decimal
    status: str = "paper_filled"


class PaperTradingSimulator:
    def __init__(self, limits: RiskLimits, buying_power: Decimal) -> None:
        if buying_power < 0:
            raise ValueError("Buying power cannot be negative")
        self.limits = limits
        self.buying_power = buying_power
        self._processed_ids: set[str] = set()
        self._fills: list[SimulatedFill] = []

    @property
    def fills(self) -> tuple[SimulatedFill, ...]:
        return tuple(self._fills)

    def submit(self, intent: OrderIntent) -> SimulatedFill:
        if intent.intent_id in self._processed_ids:
            raise OrderValidationError("Duplicate paper order intent")
        if intent.status is not OrderStatus.DRAFT:
            raise OrderValidationError("Only draft intents can enter simulation")
        intent.validate(self.limits, self.buying_power)
        fill = SimulatedFill(
            intent_id=intent.intent_id,
            symbol=intent.symbol,
            quantity=intent.quantity,
            price=intent.limit_price,
            total_value=intent.estimated_value,
        )
        self._processed_ids.add(intent.intent_id)
        self._fills.append(fill)
        self.buying_power -= fill.total_value
        return fill
