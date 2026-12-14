from datetime import date, datetime, timedelta, timezone

import pytest

from engine.market_state import (
    MarketGateDecision,
    MarketPhase,
    MarketStateError,
    MarketStateEvent,
    evaluate_market_state,
)


NOW = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)
SESSION = date(2026, 12, 14)
APPROVED = frozenset({"official-feed"})


def event(**overrides):
    values = dict(
        event_id="evt-001",
        symbol="TEST",
        session_date=SESSION,
        phase=MarketPhase.CONTINUOUS,
        observed_at=NOW,
        source_id="official-feed",
        source_verified=True,
        order_entry_permitted=True,
    )
    values.update(overrides)
    return MarketStateEvent(**values)


def evaluate(item, **overrides):
    values = dict(
        expected_symbol="TEST",
        expected_session_date=SESSION,
        approved_source_ids=APPROVED,
        now=NOW,
    )
    values.update(overrides)
    return evaluate_market_state(item, **values)


def test_fresh_trusted_continuous_event_is_ready():
    result = evaluate(event())
    assert result.decision is MarketGateDecision.READY


@pytest.mark.parametrize(
    ("phase", "expected"),
    [
        (MarketPhase.PRE_OPEN, MarketGateDecision.WAITING),
        (MarketPhase.OPENING_AUCTION, MarketGateDecision.WAITING),
        (MarketPhase.HALTED, MarketGateDecision.BLOCKED),
        (MarketPhase.CLOSED, MarketGateDecision.BLOCKED),
        (MarketPhase.UNKNOWN, MarketGateDecision.BLOCKED),
    ],
)
def test_non_continuous_phases_never_become_ready(phase, expected):
    assert evaluate(event(phase=phase)).decision is expected


def test_order_entry_must_be_explicitly_permitted():
    result = evaluate(event(order_entry_permitted=False))
    assert result.decision is MarketGateDecision.BLOCKED


def test_source_must_be_verified_and_allowlisted():
    assert evaluate(event(source_verified=False)).decision is MarketGateDecision.UNTRUSTED_SOURCE
    assert evaluate(event(source_id="unlisted-feed")).decision is MarketGateDecision.UNTRUSTED_SOURCE


def test_symbol_and_session_must_match_approved_order():
    assert evaluate(event(symbol="OTHER")).decision is MarketGateDecision.WRONG_SYMBOL
    assert evaluate(event(session_date=date(2026, 12, 15))).decision is MarketGateDecision.WRONG_SESSION


def test_stale_event_is_rejected():
    old = NOW - timedelta(seconds=3)
    assert evaluate(event(observed_at=old)).decision is MarketGateDecision.STALE


def test_far_future_event_is_rejected():
    future = NOW + timedelta(seconds=2)
    assert evaluate(event(observed_at=future)).decision is MarketGateDecision.INVALID_TIME


def test_small_future_skew_is_tolerated():
    future = NOW + timedelta(milliseconds=100)
    assert evaluate(event(observed_at=future)).decision is MarketGateDecision.READY


def test_naive_event_timestamp_is_rejected():
    with pytest.raises(MarketStateError, match="timezone-aware"):
        event(observed_at=datetime(2026, 12, 14, 9, 0))


def test_naive_current_time_is_not_ready():
    result = evaluate(event(), now=datetime(2026, 12, 14, 9, 0))
    assert result.decision is MarketGateDecision.INVALID_TIME



def test_manual_fixture_source_can_never_authorize_market_trigger():
    item = event(source_id="MANUAL_SANITIZED_FIXTURE")
    assert evaluate(item).decision is MarketGateDecision.UNTRUSTED_SOURCE


def test_fixture_namespace_can_never_authorize_market_trigger():
    item = event(source_id="fixture:manual-example")
    assert evaluate(item).decision is MarketGateDecision.UNTRUSTED_SOURCE


def test_non_market_state_object_is_rejected():
    from engine.easytrader_fixture_contract import parse_quote_fixture

    quote = parse_quote_fixture(
        {
            "symbol": "TEST",
            "last_price": "1250",
            "observed_at": NOW.isoformat(),
        },
        expected_symbol="TEST",
        now=NOW,
    )
    with pytest.raises(MarketStateError, match="MarketStateEvent"):
        evaluate(quote)
