from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from engine.ipo_data import (
    CurrencyUnit, IPOImportError, IPOOfferRecord, load_offer_json
)


NOW = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)


def payload(**overrides):
    data = {
        "symbol": "IPO1",
        "offer_price": "12500.50",
        "max_quantity_per_person": 300,
        "minimum_quantity": 1,
        "currency_unit": "IRR",
        "source": {
            "source_name": "Official exchange announcement",
            "source_reference": "https://example.invalid/ipo/notice-1",
            "published_at": "2026-12-07T08:00:00Z",
            "retrieved_at": "2026-12-07T08:30:00Z",
            "source_kind": "official",
            "verification_status": "verified",
            "reviewer_reference": "review-001",
        },
    }
    data.update(overrides)
    return data


def test_verified_fresh_official_record_is_ready():
    record = IPOOfferRecord.from_mapping(payload())
    assert record.order_readiness(NOW, timedelta(hours=2)) == (
        True, "ready_for_human_review"
    )
    assert record.to_order_offer(NOW, timedelta(hours=2)).symbol == "IPO1"


def test_stale_record_is_blocked():
    record = IPOOfferRecord.from_mapping(payload())
    assert record.order_readiness(NOW, timedelta(minutes=10)) == (
        False, "source_stale"
    )
    with pytest.raises(IPOImportError, match="source_stale"):
        record.to_order_offer(NOW, timedelta(minutes=10))


@pytest.mark.parametrize("unit", ["", "RIAL", "TOMAN", None])
def test_ambiguous_currency_unit_is_rejected(unit):
    with pytest.raises(IPOImportError, match="currency_unit"):
        IPOOfferRecord.from_mapping(payload(currency_unit=unit))


def test_float_price_is_rejected():
    with pytest.raises(IPOImportError, match="decimal string"):
        IPOOfferRecord.from_mapping(payload(offer_price=12500.5))


def test_missing_source_metadata_is_rejected():
    with pytest.raises(IPOImportError, match="source metadata"):
        IPOOfferRecord.from_mapping(payload(source=None))


def test_conflicted_source_is_blocked():
    source = dict(payload()["source"], verification_status="conflicted")
    record = IPOOfferRecord.from_mapping(payload(source=source))
    assert record.order_readiness(NOW, timedelta(hours=2)) == (
        False, "source_conflicted"
    )


def test_broker_displayed_data_is_not_live_order_ready():
    source = dict(payload()["source"], source_kind="broker_displayed")
    record = IPOOfferRecord.from_mapping(payload(source=source))
    assert record.order_readiness(NOW, timedelta(hours=2)) == (
        False, "source_not_official"
    )


def test_naive_timestamp_is_rejected():
    source = dict(payload()["source"], retrieved_at="2026-12-07T08:30:00")
    with pytest.raises(IPOImportError, match="timezone"):
        IPOOfferRecord.from_mapping(payload(source=source))


def test_json_loader_accepts_valid_document():
    import json
    record = load_offer_json(json.dumps(payload()))
    assert record.currency_unit.value == "IRR"


def test_json_loader_rejects_invalid_json():
    with pytest.raises(IPOImportError, match="Invalid JSON"):
        load_offer_json("{not-json}")


def test_calculation_rejects_rial_toman_mismatch():
    record = IPOOfferRecord.from_mapping(payload())
    with pytest.raises(IPOImportError, match="does not match"):
        record.calculate_quantity(
            Decimal("1000000"), Decimal("1000000"),
            CurrencyUnit.IRT, NOW, timedelta(hours=2)
        )


def test_calculation_accepts_matching_currency_unit():
    record = IPOOfferRecord.from_mapping(payload())
    quantity = record.calculate_quantity(
        Decimal("1000000"), Decimal("500000"),
        CurrencyUnit.IRR, NOW, timedelta(hours=2)
    )
    assert quantity == 39
