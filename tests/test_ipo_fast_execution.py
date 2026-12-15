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


def test_live_dispatch_is_disabled_even_when_all_preconditions_pass():
    called = []
    with pytest.raises(FastIPOError, match="Live broker dispatch is disabled"):
        FastIPOCoordinator().on_offer_started(
            prepared(),
            detected_at=datetime.now(timezone.utc),
            dispatcher=lambda *_: called.append(True),
        )
    assert called == []


def test_unarmed_order_is_rejected_before_disabled_dispatch_gate():
    called = []
    with pytest.raises(FastIPOError, match="ARMED"):
        FastIPOCoordinator().on_offer_started(
            prepared(armed=False),
            detected_at=datetime.now(timezone.utc),
            dispatcher=lambda *_: called.append(True),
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
    with pytest.raises(FastIPOError, match="validated"):
        FastIPOCoordinator().on_offer_started(
            prepared(**overrides),
            detected_at=datetime.now(timezone.utc),
            dispatcher=lambda *_: called.append(True),
        )
    assert called == []


def test_naive_trigger_timestamp_is_rejected():
    with pytest.raises(FastIPOError, match="timezone-aware"):
        FastIPOCoordinator().on_offer_started(
            prepared(),
            detected_at=datetime(2026, 12, 8, 9, 0),
            dispatcher=lambda *_: None,
        )
