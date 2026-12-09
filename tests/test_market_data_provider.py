from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from engine.market_data import (
    DailyBar, Instrument, Market, MarketDataStore, PriceUnit, SourceProvenance,
)
from engine.market_data_provider import (
    MarketDataIngestionService, MarketDataSnapshot, ProviderError,
)


class FixtureProvider:
    name = "approved-fixture"

    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.requested_range = None

    def fetch_snapshot(self, *, start_day, end_day):
        self.requested_range = (start_day, end_day)
        return self.snapshot


def make_snapshot(*, trading_day=date(2026, 12, 8)):
    source = SourceProvenance(
        source_name="approved-fixture",
        source_reference="fixture://snapshot/1",
        retrieved_at=datetime(2026, 12, 8, 10, tzinfo=timezone.utc),
        published_at=datetime(2026, 12, 8, 9, tzinfo=timezone.utc),
        parser_version="test-1",
    )
    instrument = Instrument("instrument-1", "TEST", Market.BORSE, ins_code="12345")
    bar = DailyBar(
        "instrument-1", trading_day, Decimal("100"), Decimal("110"),
        Decimal("90"), Decimal("105"), 1000, Decimal("105000"),
        PriceUnit.IRR, source,
    )
    return MarketDataSnapshot(source, (instrument,), (bar,), {"rows": [1]})


def test_ingestion_service_accepts_allowlisted_provider(tmp_path):
    store = MarketDataStore(tmp_path / "market.sqlite3")
    provider = FixtureProvider(make_snapshot())
    service = MarketDataIngestionService(
        store, allowed_provider_names=("approved-fixture",)
    )
    result = service.ingest(
        provider, start_day=date(2026, 12, 8), end_day=date(2026, 12, 8)
    )
    assert result.instruments_seen == 1
    assert result.bars_seen == 1
    assert result.ingestion.inserted_bars == 1
    assert store.get_daily_bars("instrument-1")[0]["close"] == "105"


def test_ingestion_service_blocks_unapproved_provider_before_fetch(tmp_path):
    store = MarketDataStore(tmp_path / "market.sqlite3")
    provider = FixtureProvider(make_snapshot())
    service = MarketDataIngestionService(store)
    with pytest.raises(ProviderError, match="not allowlisted"):
        service.ingest(
            provider, start_day=date(2026, 12, 8), end_day=date(2026, 12, 8)
        )
    assert provider.requested_range is None


def test_ingestion_service_rejects_snapshot_identity_mismatch(tmp_path):
    store = MarketDataStore(tmp_path / "market.sqlite3")
    snapshot = make_snapshot()
    bad_source = SourceProvenance(
        "different-source", snapshot.source.source_reference,
        snapshot.source.retrieved_at, snapshot.source.published_at,
        snapshot.source.parser_version,
    )
    bad = MarketDataSnapshot(
        bad_source, snapshot.instruments, (), snapshot.raw_payload
    )
    provider = FixtureProvider(bad)
    service = MarketDataIngestionService(
        store, allowed_provider_names=("approved-fixture",)
    )
    with pytest.raises(ProviderError, match="does not match"):
        service.ingest(
            provider, start_day=date(2026, 12, 8), end_day=date(2026, 12, 8)
        )


def test_ingestion_service_rejects_out_of_range_bars(tmp_path):
    store = MarketDataStore(tmp_path / "market.sqlite3")
    provider = FixtureProvider(make_snapshot(trading_day=date(2026, 12, 7)))
    service = MarketDataIngestionService(
        store, allowed_provider_names=("approved-fixture",)
    )
    with pytest.raises(ProviderError, match="outside requested"):
        service.ingest(
            provider, start_day=date(2026, 12, 8), end_day=date(2026, 12, 8)
        )
    assert store.get_daily_bars("instrument-1") == []


def test_snapshot_rejects_duplicate_daily_bars():
    snapshot = make_snapshot()
    duplicate = MarketDataSnapshot(
        snapshot.source, snapshot.instruments,
        snapshot.daily_bars + snapshot.daily_bars, snapshot.raw_payload,
    )
    with pytest.raises(ProviderError, match="duplicate instrument/day"):
        duplicate.validate("approved-fixture")


def test_provider_date_range_must_be_ordered(tmp_path):
    store = MarketDataStore(tmp_path / "market.sqlite3")
    provider = FixtureProvider(make_snapshot())
    service = MarketDataIngestionService(
        store, allowed_provider_names=("approved-fixture",)
    )
    with pytest.raises(ProviderError, match="cannot be after"):
        service.ingest(
            provider, start_day=date(2026, 12, 9), end_day=date(2026, 12, 8)
        )


def test_provider_date_range_rejects_datetime_objects(tmp_path):
    from datetime import datetime, timezone

    store = MarketDataStore(tmp_path / "market.sqlite3")
    provider = FixtureProvider(make_snapshot())
    service = MarketDataIngestionService(
        store, allowed_provider_names=("approved-fixture",)
    )
    with pytest.raises(ProviderError, match="not a datetime"):
        service.ingest(
            provider,
            start_day=datetime(2026, 12, 8, tzinfo=timezone.utc),
            end_day=date(2026, 12, 8),
        )
