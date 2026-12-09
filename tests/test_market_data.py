from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from engine.market_data import (
    DailyBar,
    Instrument,
    Market,
    MarketDataError,
    MarketDataStore,
    PriceUnit,
    QualitySeverity,
    SourceProvenance,
)


def source(at="2026-12-08T10:00:00+00:00"):
    return SourceProvenance(
        source_name="fixture",
        source_reference="fixture://daily-bars",
        retrieved_at=datetime.fromisoformat(at),
        published_at=datetime.fromisoformat("2026-12-08T09:00:00+00:00"),
        parser_version="test-1",
    )


def bar(src, *, close="105", volume=1000):
    return DailyBar(
        instrument_id="ins-1",
        trading_day=date(2026, 12, 7),
        open=Decimal("100"),
        high=Decimal("110"),
        low=Decimal("95"),
        close=Decimal(close),
        volume=volume,
        traded_value=Decimal("105000"),
        price_unit=PriceUnit.IRR,
        source=src,
    )


def setup_store(tmp_path):
    store = MarketDataStore(tmp_path / "market.sqlite3")
    store.upsert_instruments([
        Instrument("ins-1", "نماد", Market.BORSE, ins_code="123456")
    ])
    return store


def test_ingest_persists_raw_snapshot_and_daily_bar(tmp_path):
    store = setup_store(tmp_path)
    src = source()
    result = store.ingest_daily_bars(
        [bar(src)], raw_payload={"rows": [{"close": "105"}]}, source=src
    )
    assert result.inserted_bars == 1
    assert result.updated_bars == 0
    assert result.unchanged_bars == 0
    assert store.snapshot_count() == 1
    assert store.get_daily_bars("ins-1")[0]["close"] == "105"


def test_replaying_identical_payload_is_idempotent(tmp_path):
    store = setup_store(tmp_path)
    src = source()
    payload = {"rows": [{"close": "105"}]}
    first = store.ingest_daily_bars([bar(src)], raw_payload=payload, source=src)
    second = store.ingest_daily_bars([bar(src)], raw_payload=payload, source=src)
    assert first.snapshot_id == second.snapshot_id
    assert second.inserted_bars == 0
    assert second.updated_bars == 0
    assert second.unchanged_bars == 1
    assert store.snapshot_count() == 1


def test_source_revision_updates_bar_and_emits_warning(tmp_path):
    store = setup_store(tmp_path)
    src1 = source()
    store.ingest_daily_bars([bar(src1)], raw_payload={"v": 1}, source=src1)
    src2 = source("2026-12-08T11:00:00+00:00")
    result = store.ingest_daily_bars(
        [bar(src2, close="106")], raw_payload={"v": 2}, source=src2
    )
    assert result.updated_bars == 1
    assert result.issues[0].severity == QualitySeverity.WARN
    assert result.issues[0].code == "historical_value_revised"
    assert store.get_daily_bars("ins-1")[0]["close"] == "106"
    assert store.snapshot_count() == 2


def test_rejects_unknown_instrument_without_partial_bar_write(tmp_path):
    store = setup_store(tmp_path)
    src = source()
    unknown = DailyBar(
        "missing", date(2026, 12, 7), Decimal("100"), Decimal("110"),
        Decimal("90"), Decimal("105"), 10, None, PriceUnit.IRR, src
    )
    with pytest.raises(MarketDataError, match="Unknown instrument"):
        store.ingest_daily_bars(
            [unknown], raw_payload={"x": 1}, source=src
        )
    assert store.get_daily_bars("ins-1") == []


def test_rejects_invalid_ohlc_and_negative_volume():
    src = source()
    with pytest.raises(MarketDataError, match="high"):
        DailyBar(
            "ins-1", date(2026, 12, 7), Decimal("100"), Decimal("99"),
            Decimal("95"), Decimal("105"), 1, None, PriceUnit.IRR, src
        ).validate()
    with pytest.raises(MarketDataError, match="volume"):
        bar(src, volume=-1).validate()


def test_provenance_requires_timezone_and_ordered_timestamps():
    with pytest.raises(MarketDataError, match="timezone-aware"):
        SourceProvenance("src", "ref", datetime(2026, 12, 8)).validate()
    with pytest.raises(MarketDataError, match="precede"):
        SourceProvenance(
            "src", "ref",
            datetime(2026, 12, 8, 8, tzinfo=timezone.utc),
            datetime(2026, 12, 8, 9, tzinfo=timezone.utc),
        ).validate()


def test_instrument_code_must_be_numeric():
    with pytest.raises(MarketDataError, match="digits"):
        Instrument("id", "SYM", Market.BORSE, ins_code="12x").validate()


def test_data_status_reports_fresh_stale_and_future_retrieval(tmp_path):
    from datetime import timedelta

    store = setup_store(tmp_path)
    src = source()
    store.ingest_daily_bars([bar(src)], raw_payload={"v": 1}, source=src)

    fresh = store.get_data_status(
        "ins-1",
        as_of=datetime.fromisoformat("2026-12-08T10:05:00+00:00"),
        max_age=timedelta(minutes=10),
    )
    assert fresh["status"] == "fresh"
    assert fresh["is_fresh"] is True

    stale = store.get_data_status(
        "ins-1",
        as_of=datetime.fromisoformat("2026-12-08T11:00:00+00:00"),
        max_age=timedelta(minutes=10),
    )
    assert stale["status"] == "stale"
    assert stale["is_fresh"] is False

    future = store.get_data_status(
        "ins-1",
        as_of=datetime.fromisoformat("2026-12-08T09:00:00+00:00"),
        max_age=timedelta(minutes=10),
    )
    assert future["status"] == "future_timestamp"
    assert future["is_fresh"] is False


def test_data_status_returns_none_when_symbol_has_no_bars(tmp_path):
    from datetime import timedelta

    store = setup_store(tmp_path)
    assert store.get_data_status(
        "ins-1",
        as_of=datetime.fromisoformat("2026-12-08T10:00:00+00:00"),
        max_age=timedelta(minutes=5),
    ) is None


def test_data_status_rejects_naive_time_and_invalid_age(tmp_path):
    from datetime import timedelta

    store = setup_store(tmp_path)
    with pytest.raises(MarketDataError, match="timezone-aware"):
        store.get_data_status(
            "ins-1", as_of=datetime(2026, 12, 8),
            max_age=timedelta(minutes=5),
        )
    with pytest.raises(MarketDataError, match="positive timedelta"):
        store.get_data_status(
            "ins-1",
            as_of=datetime.now(timezone.utc),
            max_age=timedelta(0),
        )


def test_daily_bar_rejects_unknown_price_unit():
    src = source()
    candidate = bar(src)
    invalid = DailyBar(
        candidate.instrument_id, candidate.trading_day,
        candidate.open, candidate.high, candidate.low, candidate.close,
        candidate.volume, candidate.traded_value, "RIAL", src,
    )
    with pytest.raises(MarketDataError, match="IRR or IRT"):
        invalid.validate()


def test_require_fresh_data_fails_closed_for_missing_or_stale_data(tmp_path):
    from datetime import timedelta

    store = setup_store(tmp_path)
    checked_at = datetime.fromisoformat("2026-12-08T10:00:00+00:00")
    with pytest.raises(MarketDataError, match="No market data"):
        store.require_fresh_data(
            "ins-1", as_of=checked_at, max_age=timedelta(minutes=5)
        )

    src = source()
    store.ingest_daily_bars([bar(src)], raw_payload={"v": 1}, source=src)
    fresh = store.require_fresh_data(
        "ins-1",
        as_of=datetime.fromisoformat("2026-12-08T10:02:00+00:00"),
        max_age=timedelta(minutes=5),
    )
    assert fresh["is_fresh"] is True

    with pytest.raises(MarketDataError, match="not fresh: stale"):
        store.require_fresh_data(
            "ins-1",
            as_of=datetime.fromisoformat("2026-12-08T11:00:00+00:00"),
            max_age=timedelta(minutes=5),
        )
