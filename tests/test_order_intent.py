from decimal import Decimal

import pytest

from engine.order_intent import (
    IntentRegistry,
    OrderIntent,
    OrderValidationError,
    RiskLimits,
)


@pytest.fixture
def limits():
    return RiskLimits(
        max_capital=Decimal("1000000"),
        max_quantity=1000,
        min_price=Decimal("100"),
        max_price=Decimal("10000"),
    )


def test_valid_draft_passes(limits):
    intent = OrderIntent("intent-001", "TEST", 10, Decimal("2500"))
    intent.validate(limits, Decimal("50000"))


def test_capital_limit_is_enforced(limits):
    intent = OrderIntent("intent-002", "TEST", 500, Decimal("2500"))
    with pytest.raises(OrderValidationError, match="capital limit"):
        intent.validate(limits, Decimal("2000000"))


def test_buying_power_is_enforced(limits):
    intent = OrderIntent("intent-003", "TEST", 10, Decimal("2500"))
    with pytest.raises(OrderValidationError, match="buying power"):
        intent.validate(limits, Decimal("1000"))


def test_duplicate_intent_id_is_rejected():
    registry = IntentRegistry()
    intent = OrderIntent("intent-004", "TEST", 1, Decimal("100"))
    registry.add(intent)
    with pytest.raises(OrderValidationError, match="Duplicate"):
        registry.add(intent)
