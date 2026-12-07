from decimal import Decimal

import pytest

from engine.order_intent import OrderIntent, OrderValidationError, RiskLimits
from simulator.paper_trading import PaperTradingSimulator


@pytest.fixture
def simulator():
    limits = RiskLimits(
        max_capital=Decimal("100000"),
        max_quantity=100,
        min_price=Decimal("100"),
        max_price=Decimal("10000"),
    )
    return PaperTradingSimulator(limits, Decimal("50000"))


def test_paper_fill_reduces_buying_power(simulator):
    intent = OrderIntent("paper-1", "IPO1", 10, Decimal("1000"))
    fill = simulator.submit(intent)
    assert fill.total_value == Decimal("10000")
    assert simulator.buying_power == Decimal("40000")


def test_duplicate_paper_order_is_rejected(simulator):
    intent = OrderIntent("paper-2", "IPO1", 1, Decimal("1000"))
    simulator.submit(intent)
    with pytest.raises(OrderValidationError, match="Duplicate"):
        simulator.submit(intent)


def test_over_budget_order_is_rejected(simulator):
    intent = OrderIntent("paper-3", "IPO1", 60, Decimal("1000"))
    with pytest.raises(OrderValidationError):
        simulator.submit(intent)
