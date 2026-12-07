from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from engine.ipo_analysis import (
    IPOAnalysisStatus, analyze_ipo_offer,
)
from engine.ipo import IPODataError\nfrom engine.ipo_data import CurrencyUnit, IPOOfferRecord


NOW = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)


def make_record(**overrides):
    data = {
        "symbol": "IPO1",
        "offer_price": "12500",
        "max_quantity_per_person": 300,
        "minimum_quantity": 10,
        "currency_unit": "IRR",
        "source": {
            "source_name": "Official announcement",
            "source_reference": "notice-1",
            "published_at": "2026-12-07T08:00:00Z",
            "retrieved_at": "2026-12-07T08:30:00Z",
            "source_kind": "official",
            "verification_status": "verified",
        },
    }
    data.update(overrides)
    return IPOOfferRecord.from_mapping(data)


def analyze(record=None, **overrides):
    args = {
        "available_capital": Decimal("1000000"),
        "user_capital_limit": Decimal("500000"),
        "buying_power": Decimal("400000"),
        "capital_currency_unit": CurrencyUnit.IRR,
        "now": NOW,
        "max_source_age": timedelta(hours=2),
    }
    args.update(overrides)
    return analyze_ipo_offer(record or make_record(), **args)


def test_ready_result_is_capped_by_all_three_budgets():
    result = analyze()
    assert result.status is IPOAnalysisStatus.READY_FOR_HUMAN_REVIEW
    assert result.suggested_quantity == 32
    assert result.estimated_order_value == Decimal("400000")
    assert result.reasons == ()


def test_offer_limit_caps_quantity():
    result = analyze(
        make_record(max_quantity_per_person=20),
        buying_power=Decimal("900000"),
    )
    assert result.suggested_quantity == 20
    assert result.estimated_order_value == Decimal("250000")


def test_currency_mismatch_blocks_analysis():
    result = analyze(capital_currency_unit=CurrencyUnit.IRT)
    assert result.status is IPOAnalysisStatus.BLOCKED
    assert result.suggested_quantity == 0
    assert "currency_unit_mismatch" in result.reasons


def test_stale_source_blocks_analysis():
    result = analyze(max_source_age=timedelta(minutes=1))
    assert result.status is IPOAnalysisStatus.BLOCKED
    assert result.suggested_quantity == 0
    assert "source_stale" in result.reasons


def test_unverified_source_blocks_analysis():
    record = make_record(source={
        "source_name": "Unofficial",
        "source_reference": "ref",
        "published_at": "2026-12-07T08:00:00Z",
        "retrieved_at": "2026-12-07T08:30:00Z",
        "source_kind": "manual",
        "verification_status": "unverified",
    })
    result = analyze(record)
    assert result.status is IPOAnalysisStatus.BLOCKED
    assert "source_not_verified" in result.reasons


def test_budget_below_minimum_blocks_and_returns_zero_quantity():
    result = analyze(
        available_capital=Decimal("10000"),
        user_capital_limit=Decimal("10000"),
        buying_power=Decimal("10000"),
    )
    assert result.status is IPOAnalysisStatus.BLOCKED
    assert result.suggested_quantity == 0
    assert "affordable_quantity_below_minimum" in result.reasons


def test_additional_risk_flag_requires_review():
    result = analyze(additional_risk_flags=("manual_review_required",))
    assert result.status is IPOAnalysisStatus.BLOCKED
    assert result.suggested_quantity == 32
    assert result.reasons == ("manual_review_required",)


@pytest.mark.parametrize("value", [Decimal("-1"), Decimal("NaN"), Decimal("Infinity"), 1])
def test_invalid_money_inputs_are_rejected(value):
    with pytest.raises(IPODataError):
        analyze(available_capital=value)
