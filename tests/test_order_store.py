from decimal import Decimal

import pytest

from engine.order_intent import OrderIntent
from engine.order_store import (
    LifecycleStatus,
    OrderStoreError,
    SQLiteOrderLedger,
)


@pytest.fixture
def ledger(tmp_path):
    return SQLiteOrderLedger(str(tmp_path / "orders.sqlite3"))


def draft(intent_id="ipo-001"):
    return OrderIntent(intent_id, "IPO1", 10, Decimal("1250.50"))


def test_create_and_read_back_persisted_intent(ledger):
    created = ledger.create(draft(), actor="operator")
    assert created.intent_id == "ipo-001"
    assert created.status is LifecycleStatus.DRAFT
    assert created.limit_price == Decimal("1250.50")
    assert len(ledger.history("ipo-001")) == 1


def test_duplicate_intent_id_is_rejected(ledger):
    ledger.create(draft())
    with pytest.raises(OrderStoreError, match="Duplicate"):
        ledger.create(draft())


def test_valid_lifecycle_transitions_are_audited(ledger):
    ledger.create(draft())
    ledger.transition("ipo-001", LifecycleStatus.DRAFT,
                      LifecycleStatus.VALIDATED, "validator", "risk_checks_passed")
    ledger.transition("ipo-001", LifecycleStatus.VALIDATED,
                      LifecycleStatus.APPROVED, "operator", "human_approved")
    current = ledger.get("ipo-001")
    assert current.status is LifecycleStatus.APPROVED
    events = ledger.history("ipo-001")
    assert [event.to_status for event in events] == [
        LifecycleStatus.DRAFT, LifecycleStatus.VALIDATED, LifecycleStatus.APPROVED
    ]


def test_unknown_outcome_can_only_be_reconciled(ledger):
    ledger.create(draft())
    ledger.transition("ipo-001", LifecycleStatus.DRAFT,
                      LifecycleStatus.VALIDATED, "validator", "valid")
    ledger.transition("ipo-001", LifecycleStatus.VALIDATED,
                      LifecycleStatus.APPROVED, "operator", "approved")
    ledger.transition("ipo-001", LifecycleStatus.APPROVED,
                      LifecycleStatus.SUBMITTING, "system", "submission_started")
    ledger.transition("ipo-001", LifecycleStatus.SUBMITTING,
                      LifecycleStatus.UNKNOWN, "system", "timeout_after_submit")
    with pytest.raises(OrderStoreError, match="not allowed"):
        ledger.transition("ipo-001", LifecycleStatus.UNKNOWN,
                          LifecycleStatus.SUBMITTING, "system", "retry")
    ledger.transition("ipo-001", LifecycleStatus.UNKNOWN,
                      LifecycleStatus.RECONCILED, "operator", "checked_broker_orders")
    assert ledger.get("ipo-001").status is LifecycleStatus.RECONCILED


def test_stale_expected_status_prevents_concurrent_overwrite(ledger):
    ledger.create(draft())
    ledger.transition("ipo-001", LifecycleStatus.DRAFT,
                      LifecycleStatus.VALIDATED, "validator", "valid")
    with pytest.raises(OrderStoreError, match="concurrently"):
        ledger.transition("ipo-001", LifecycleStatus.DRAFT,
                          LifecycleStatus.CANCELLED, "operator", "cancel")


def test_restart_keeps_order_and_audit_history(tmp_path):
    db = str(tmp_path / "restart.sqlite3")
    first = SQLiteOrderLedger(db)
    first.create(draft("persist-001"))
    first.transition("persist-001", LifecycleStatus.DRAFT,
                     LifecycleStatus.VALIDATED, "validator", "valid")
    restarted = SQLiteOrderLedger(db)
    assert restarted.get("persist-001").status is LifecycleStatus.VALIDATED
    assert len(restarted.history("persist-001")) == 2


def test_illegal_transition_is_rejected(ledger):
    ledger.create(draft())
    with pytest.raises(OrderStoreError, match="not allowed"):
        ledger.transition("ipo-001", LifecycleStatus.DRAFT,
                          LifecycleStatus.ACCEPTED, "system", "skip_steps")
