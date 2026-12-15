from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest

from engine.market_analysis_service import MarketAnalysisService
from engine.market_data import (
    DailyBar, Instrument, Market, MarketDataError, MarketDataStore,
    PriceUnit, SourceProvenance,
)


def build_store(tmp_path, *, count=60, retrieved_at=None):
    store = MarketDataStore(tmp_path / "market.sqlite3")
    retrieved_at = retrieved_at or datetime(2026, 3, 1, 10, tzinfo=timezone.utc)
    source = SourceProvenance(
        "fixture", "fixture://daily-bars", retrieved_at,
        parser_version="test-1",
    )
    store.upsert_instruments([
        Instrument("instrument-1", "TEST", Market.BORSE)
    ])
    first_day = date(2026, 1, 1)
    bars = []
    previous = Decimal("100")
    for index in range(count):
        close = Decimal("100") + Decimal(index) * Decimal("1.5")
        bars.append(DailyBar(
            instrument_id="instrument-1",
            trading_day=first_day + timedelta(days=index),
            open=previous,
            high=max(previous, close) + Decimal("1"),
            low=min(previous, close) - Decimal("1"),
            close=close,
            volume=1000 + index * 10,
            traded_value=None,
            price_unit=PriceUnit.IRR,
            source=source,
        ))
        previous = close
    store.ingest_daily_bars(
        bars, raw_payload={"fixture_rows": count}, source=source
    )
    return store, bars[-1].trading_day, retrieved_at


def test_market_analysis_service_runs_end_to_end_from_persisted_bars(tmp_path):
    store, market_date, retrieved_at = build_store(tmp_path)
    result = MarketAnalysisService(store).analyze(
        "instrument-1", "TEST",
        as_of=retrieved_at + timedelta(minutes=1),
        market_date=market_date,
        max_age=timedelta(hours=1),
    )
    assert result.instrument_id == "instrument-1"
    assert result.freshness["status"] == "fresh"
    assert result.technical.symbol == "TEST"
    assert result.technical.as_of == market_date
    assert result.technical.close == 188.5
    assert result.technical.buy_reasons or result.technical.sell_reasons


def test_market_analysis_service_blocks_stale_source_snapshot(tmp_path):
    old_retrieval = datetime(2026, 2, 1, 10, tzinfo=timezone.utc)
    store, market_date, _ = build_store(tmp_path, retrieved_at=old_retrieval)
    with pytest.raises(MarketDataError, match="not fresh: stale"):
        MarketAnalysisService(store).analyze(
            "instrument-1", "TEST",
            as_of=datetime(2026, 3, 1, 10, tzinfo=timezone.utc),
            market_date=market_date,
            max_age=timedelta(hours=1),
        )


def test_market_analysis_service_blocks_old_market_session_data(tmp_path):
    store, market_date, retrieved_at = build_store(tmp_path)
    with pytest.raises(MarketDataError, match="Market data is stale"):
        MarketAnalysisService(store).analyze(
            "instrument-1", "TEST",
            as_of=retrieved_at + timedelta(minutes=1),
            market_date=market_date + timedelta(days=10),
            max_age=timedelta(hours=1),
            max_age_days=4,
        )


def test_market_analysis_service_blocks_insufficient_history(tmp_path):
    store, market_date, retrieved_at = build_store(tmp_path, count=12)
    with pytest.raises(MarketDataError, match="At least 30"):
        MarketAnalysisService(store).analyze(
            "instrument-1", "TEST",
            as_of=retrieved_at + timedelta(minutes=1),
            market_date=market_date,
            max_age=timedelta(hours=1),
        )


def test_market_analysis_service_requires_explicit_exchange_date(tmp_path):
    store, market_date, retrieved_at = build_store(tmp_path)
    with pytest.raises(MarketDataError, match="exchange-local date"):
        MarketAnalysisService(store).analyze(
            "instrument-1", "TEST",
            as_of=retrieved_at + timedelta(minutes=1),
            market_date=datetime(2026, 3, 1, tzinfo=timezone.utc),
            max_age=timedelta(hours=1),
        )



def test_market_analysis_service_rejects_caller_symbol_mismatch(tmp_path):
    store, market_date, retrieved_at = build_store(tmp_path)
    with pytest.raises(MarketDataError, match="Symbol mismatch"):
        MarketAnalysisService(store).analyze(
            "instrument-1", "WRONG",
            as_of=retrieved_at + timedelta(minutes=1),
            market_date=market_date,
            max_age=timedelta(hours=1),
        )


def test_market_analysis_service_rejects_inactive_instrument(tmp_path):
    store, market_date, retrieved_at = build_store(tmp_path)
    store.upsert_instruments([
        Instrument("instrument-1", "TEST", Market.BORSE, active=False)
    ])
    with pytest.raises(MarketDataError, match="Inactive instrument"):
        MarketAnalysisService(store).analyze(
            "instrument-1", "TEST",
            as_of=retrieved_at + timedelta(minutes=1),
            market_date=market_date,
            max_age=timedelta(hours=1),
        )


def test_market_analysis_service_rejects_mixed_price_units(tmp_path):
    store, market_date, retrieved_at = build_store(tmp_path)
    source = SourceProvenance(
        "fixture", "fixture://mixed-unit-row",
        retrieved_at + timedelta(seconds=10), parser_version="test-1",
    )
    store.ingest_daily_bars(
        [DailyBar(
            instrument_id="instrument-1",
            trading_day=market_date + timedelta(days=1),
            open=Decimal("190"),
            high=Decimal("192"),
            low=Decimal("189"),
            close=Decimal("191"),
            volume=2000,
            traded_value=None,
            price_unit=PriceUnit.IRT,
            source=source,
        )],
        raw_payload={"mixed_unit": True},
        source=source,
    )
    with pytest.raises(MarketDataError, match="Mixed price units"):
        MarketAnalysisService(store).analyze(
            "instrument-1", "TEST",
            as_of=retrieved_at + timedelta(minutes=1),
            market_date=market_date + timedelta(days=1),
            max_age=timedelta(hours=1),
        )
