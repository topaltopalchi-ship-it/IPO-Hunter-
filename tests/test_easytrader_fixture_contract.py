from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from engine.easytrader_fixture_contract import (
    EasyTraderFixtureError,
    parse_quote_fixture,
)


NOW = datetime(2026, 12, 14, 10, 0, 0, tzinfo=timezone.utc)


def fixture(**overrides):
    payload = {
        "symbol": "TEST",
        "last_price": "1250.50",
        "observed_at": "2026-12-14T09:59:59.500Z",
    }
    payload.update(overrides)
    return payload


def test_parses_fresh_manual_fixture_without_live_eligibility():
    result = parse_quote_fixture(
        fixture(), expected_symbol="TEST", now=NOW
    )

    assert result.symbol == "TEST"
    assert result.last_price == Decimal("1250.50")
    assert result.origin == "MANUAL_SANITIZED_FIXTURE"
    assert result.live_trading_eligible is False


def test_rejects_wrong_symbol():
    with pytest.raises(EasyTraderFixtureError, match="does not match"):
        parse_quote_fixture(
            fixture(symbol="OTHER"), expected_symbol="TEST", now=NOW
        )


@pytest.mark.parametrize("price", ["0", "-1", "NaN", "Infinity", True, None, "bad"])
def test_rejects_invalid_prices(price):
    with pytest.raises(EasyTraderFixtureError):
        parse_quote_fixture(
            fixture(last_price=price), expected_symbol="TEST", now=NOW
        )


def test_rejects_stale_fixture():
    old = (NOW - timedelta(seconds=5)).isoformat()
    with pytest.raises(EasyTraderFixtureError, match="stale"):
        parse_quote_fixture(
            fixture(observed_at=old), expected_symbol="TEST", now=NOW
        )


def test_rejects_timestamp_too_far_in_future():
    future = (NOW + timedelta(seconds=2)).isoformat()
    with pytest.raises(EasyTraderFixtureError, match="future"):
        parse_quote_fixture(
            fixture(observed_at=future), expected_symbol="TEST", now=NOW
        )


def test_rejects_timezone_naive_timestamp():
    with pytest.raises(EasyTraderFixtureError, match="timezone"):
        parse_quote_fixture(
            fixture(observed_at="2026-12-14T09:59:59"), expected_symbol="TEST", now=NOW
        )


def test_rejects_missing_required_fields():
    with pytest.raises(EasyTraderFixtureError, match="symbol"):
        parse_quote_fixture(
            {"last_price": "10", "observed_at": NOW.isoformat()},
            expected_symbol="TEST",
            now=NOW,
        )


def test_rejects_naive_current_time():
    with pytest.raises(EasyTraderFixtureError, match="now"):
        parse_quote_fixture(
            fixture(), expected_symbol="TEST", now=datetime(2026, 12, 14, 10, 0, 0)
        )
