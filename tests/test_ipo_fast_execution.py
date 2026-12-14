from datetime import datetime, timezone

import pytest

from engine.ipo_fast_execution import (
    FastIPOCoordinator,
    FastIPOError,
    PreparedIPOOrder,
)


def prepared(**overrides):
    values = dict(
        intent_id="ipo-2026-user-1",
        symbol="IPO1",
        quantity=100,
        limit_price="12500",
        validated=True,
        source_verified=True,
        user_approved=True,
        armed=True,
    )
    values.update(overrides)
    return PreparedIPOOrder(**values)


def test_dispatch_handoff_records_latency_and_idempotency_key():
    seen = []
    coordinator = FastIPOCoordinator(target_latency_ms=300)
    receipt = coordinator.on_offer_started(
        prepared(),
        detected_at=datetime.now(timezone.utc),
        dispatcher=lambda order, key: seen.append((order.symbol, key)),
        broker_api_authorized=True,
    )
    assert seen == [("IPO1", "ipo-2026-user-1")]
    assert receipt.latency_ms >= 0
    assert receipt.within_target is (receipt.latency_ms < 300)


def test_unarmed_order_never_dispatches_even_when_other_checks_pass():
    called = []
    with pytest.raises(FastIPOError, match="ARMED"):
        FastIPOCoordinator().on_offer_started(
            prepared(armed=False),
            detected_at=datetime.now(timezone.utc),
            dispatcher=lambda *_: called.append(True),
            broker_api_authorized=True,
        )
    assert called == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"validated": False},
        {"source_verified": False},
        {"user_approved": False},
    ],
)
def test_unverified_or_unapproved_order_never_dispatches(overrides):
    called = []
    with pytest.raises(FastIPOError):
        FastIPOCoordinator().on_offer_started(
            prepared(**overrides),
            detected_at=datetime.now(timezone.utc),
            dispatcher=lambda *_: called.append(True),
            broker_api_authorized=True,
        )
    assert called == []


def test_dispatch_requires_explicit_official_api_authorization():
    called = []
    with pytest.raises(FastIPOError, match="authorization"):
        FastIPOCoordinator().on_offer_started(
            prepared(),
            detected_at=datetime.now(timezone.utc),
            dispatcher=lambda *_: called.append(True),
        )
    assert called == []


def test_duplicate_dispatch_is_blocked_even_after_first_handoff():
    coordinator = FastIPOCoordinator()
    kwargs = dict(
        detected_at=datetime.now(timezone.utc),
        dispatcher=lambda *_: None,
        broker_api_authorized=True,
    )
    coordinator.on_offer_started(prepared(), **kwargs)
    with pytest.raises(FastIPOError, match="Duplicate"):
        coordinator.on_offer_started(prepared(), **kwargs)


def test_naive_trigger_timestamp_is_rejected():
    with pytest.raises(FastIPOError, match="timezone-aware"):
        FastIPOCoordinator().on_offer_started(
            prepared(),
            detected_at=datetime(2026, 12, 8, 9, 0),
            dispatcher=lambda *_: None,
            broker_api_authorized=True,
        )
