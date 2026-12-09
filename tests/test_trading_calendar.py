from datetime import date, datetime, time, timezone, timedelta

import pytest

from engine.market_data import Market, MarketDataError
from engine.trading_calendar import (
    SessionState, TradingCalendarStore, TradingSession,
)


def session(day=date(2026, 12, 9), *, trading=True, opens=time(9, 0), closes=time(12, 30)):
    return TradingSession(
        market=Market.BORSE,
        trading_day=day,
        is_trading_day=trading,
        timezone_name="Asia/Tehran",
        opens_at=opens if trading else None,
        closes_at=closes if trading else None,
        source_name="reviewed-calendar",
        source_reference="calendar-snapshot-2026-12",
        observed_at=datetime(2026, 12, 8, 10, tzinfo=timezone.utc),
    )


def test_missing_calendar_row_fails_closed_as_unknown(tmp_path):
    store = TradingCalendarStore(tmp_path / "calendar.sqlite3")
    result = store.classify(
        Market.BORSE, datetime(2026, 12, 9, 8, tzinfo=timezone.utc)
    )
    assert result["state"] == SessionState.UNKNOWN.value
    assert result["reason"] == "no_verified_calendar_record"


def test_calendar_upsert_and_idempotent_replay(tmp_path):
    store = TradingCalendarStore(tmp_path / "calendar.sqlite3")
    item = session()
    assert store.upsert_many([item]) == {
        "inserted": 1, "updated": 0, "unchanged": 0
    }
    assert store.upsert_many([item]) == {
        "inserted": 0, "updated": 0, "unchanged": 1
    }
    assert store.get(Market.BORSE, item.trading_day) == item


def test_classifies_open_preopen_closed_and_holiday(tmp_path):
    store = TradingCalendarStore(tmp_path / "calendar.sqlite3")
    day = date(2026, 12, 9)
    store.upsert_many([session(day)])
    # Tehran is UTC+3:30 in December.
    assert store.classify(
        Market.BORSE, datetime(2026, 12, 9, 5, 0, tzinfo=timezone.utc)
    )["state"] == "pre_open"
    assert store.classify(
        Market.BORSE, datetime(2026, 12, 9, 6, 0, tzinfo=timezone.utc)
    )["state"] == "open"
    assert store.classify(
        Market.BORSE, datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
    )["state"] == "closed"

    next_day = date(2026, 12, 10)
    store.upsert_many([session(next_day, trading=False)])
    assert store.classify(
        Market.BORSE, datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)
    )["state"] == "holiday"


def test_rejects_naive_time_duplicate_dates_and_invalid_session(tmp_path):
    store = TradingCalendarStore(tmp_path / "calendar.sqlite3")
    with pytest.raises(MarketDataError, match="timezone-aware"):
        store.classify(Market.BORSE, datetime(2026, 12, 9))
    with pytest.raises(MarketDataError, match="duplicate"):
        store.upsert_many([session(), session()])
    with pytest.raises(MarketDataError, match="precede"):
        session(opens=time(13), closes=time(12)).validate()
    with pytest.raises(MarketDataError, match="IANA"):
        bad = TradingSession(
            Market.BORSE, date(2026, 12, 9), True, "Mars/Tehran",
            time(9), time(12), "src", "ref",
            datetime.now(timezone.utc),
        )
        bad.validate()


def test_holiday_cannot_have_session_times():
    with pytest.raises(MarketDataError, match="holiday"):
        session(trading=False, opens=time(9)).__class__(
            Market.BORSE, date(2026, 12, 9), False, "Asia/Tehran",
            time(9), None, "src", "ref", datetime.now(timezone.utc)
        ).validate()


def test_timezone_is_configured_without_calendar_rows(tmp_path):
    store = TradingCalendarStore(tmp_path / "calendar.sqlite3")
    result = store.classify(
        Market.BORSE, datetime(2026, 12, 9, 8, tzinfo=timezone.utc)
    )
    assert result["state"] == "unknown"
    assert result["local_date"] == "2026-12-09"
    assert result["timezone"] == "Asia/Tehran"
    assert result["reason"] == "no_verified_calendar_record"


def test_rejects_calendar_timezone_different_from_market_configuration(tmp_path):
    store = TradingCalendarStore(
        tmp_path / "calendar.sqlite3",
        market_timezones={Market.BORSE: "Asia/Tehran"},
    )
    wrong_zone = TradingSession(
        Market.BORSE, date(2026, 12, 9), True, "UTC",
        time(9), time(12, 30), "reviewed-calendar", "ref",
        datetime(2026, 12, 8, 10, tzinfo=timezone.utc),
    )
    store.upsert_many([wrong_zone])
    result = store.classify(
        Market.BORSE, datetime(2026, 12, 9, 6, tzinfo=timezone.utc)
    )
    assert result["state"] == "unknown"
    assert result["reason"] == "calendar_timezone_mismatch"


def test_rejects_invalid_market_timezone_configuration(tmp_path):
    with pytest.raises(MarketDataError, match="IANA"):
        TradingCalendarStore(
            tmp_path / "calendar.sqlite3",
            market_timezones={Market.BORSE: "Mars/Tehran"},
        )
