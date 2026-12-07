from decimal import Decimal

import pytest

from engine.ipo import IPODataError, IPOOffer, calculate_order_quantity, estimate_order_value


def test_quantity_is_capped_by_budget_and_offer_limit():
    offer = IPOOffer("IPO1", Decimal("2500"), max_quantity_per_person=500)
    assert calculate_order_quantity(offer, Decimal("1000000"), Decimal("500000")) == 200


def test_quantity_is_capped_by_max_per_person():
    offer = IPOOffer("IPO1", Decimal("100"), max_quantity_per_person=50)
    assert calculate_order_quantity(offer, Decimal("100000"), Decimal("100000")) == 50


def test_below_minimum_returns_zero():
    offer = IPOOffer("IPO1", Decimal("1000"), 100, minimum_quantity=10)
    assert calculate_order_quantity(offer, Decimal("5000"), Decimal("5000")) == 0


def test_negative_capital_is_rejected():
    offer = IPOOffer("IPO1", Decimal("1000"), 100)
    with pytest.raises(IPODataError):
        calculate_order_quantity(offer, Decimal("-1"), Decimal("1000"))


def test_order_value_rejects_excess_quantity():
    offer = IPOOffer("IPO1", Decimal("1000"), 100)
    with pytest.raises(IPODataError):
        estimate_order_value(offer, 101)
