from datetime import datetime, timedelta, timezone

import pytest

from engine.ipo_data import IPOImportError, IPOOfferRecord


NOW = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)


def valid_payload():
    return {
        "symbol": "IPO2",
        "offer_price": "1000",
        "max_quantity_per_person": 100,
        "minimum_quantity": 1,
        "currency_unit": "IRT",
        "source": {
            "source_name": "Official announcement",
            "source_reference": "https://example.invalid/notice",
            "published_at": "2026-12-07T09:10:00Z",
            "retrieved_at": "2026-12-07T09:15:00Z",
            "source_kind": "official",
            "verification_status": "verified",
        },
    }


def test_future_retrieval_timestamp_is_not_fresh():
    record = IPOOfferRecord.from_mapping(valid_payload())
    assert record.order_readiness(NOW, timedelta(hours=1)) == (
        False, "source_stale"
    )


def test_negative_freshness_window_is_rejected():
    record = IPOOfferRecord.from_mapping(valid_payload())
    with pytest.raises(IPOImportError, match="max_age"):
        record.is_stale(NOW, timedelta(seconds=-1))


def test_offer_minimum_quantity_cannot_exceed_maximum():
    data = valid_payload()
    data["minimum_quantity"] = 101
    with pytest.raises(IPOImportError, match="Minimum quantity"):
        IPOOfferRecord.from_mapping(data)
