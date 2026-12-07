from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from engine.ipo_analysis import analyze_ipo_offer
from engine.ipo_data import CurrencyUnit, IPOOfferRecord
from engine.order_intent import RiskLimits
from engine.order_preparation import OrderPreparationError, prepare_order_draft
from engine.order_store import LifecycleStatus, OrderStoreError, SQLiteOrderLedger


NOW = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)


def record():
    return IPOOfferRecord.from_mapping({
        "symbol": "IPO1",
        "offer_price": "12500",
        "max_quantity_per_person": 300,
        "minimum_quantity": 10,
        "currency_unit": "IRR",
        "source": {
            "source_name": "Official announcement",
            "source_reference": "notice-ipo1",
            "published_at": "2026-12-07T08:00:00Z",
            "retrieved_at": "2026-12-07T08:30:00Z",
            "source_kind": "official",
            "verification_status": "verified",
        },
    })


def analysis(rec=None):
    rec = rec or record()
    return analyze_ipo_offer(
        rec,
        available_capital=Decimal("1000000"),
        user_capital_limit=Decimal("500000"),
        buying_power=Decimal("400000"),
        capital_currency_unit=CurrencyUnit.IRR,
        now=NOW,
        max_source_age=timedelta(hours=2),
    )


def limits():
    return RiskLimits(
        max_capital=Decimal("400000"),
        max_quantity=100,
        min_price=Decimal("10000"),
        max_price=Decimal("15000"),
    )


def prepare(ledger, result=None, rec=None, **kwargs):
    rec = rec or record()
    args = {
        "intent_id": "ipo1-2026-12-07-user1",
        "risk_limits": limits(),
        "buying_power": Decimal("400000"),
        "ledger": ledger,
        "actor": "operator",
    }
    args.update(kwargs)
    return prepare_order_draft(result or analysis(rec), rec, **args)


def test_ready_analysis_becomes_persisted_validated_draft(tmp_path):
    ledger = SQLiteOrderLedger(str(tmp_path / "orders.db"))
    stored = prepare(ledger)
    assert stored.status is LifecycleStatus.VALIDATED
    assert stored.symbol == "IPO1"
    assert stored.quantity == 32
    assert stored.limit_price == Decimal("12500")
    events = ledger.history(stored.intent_id)
    assert [event.to_status for event in events] == [
        LifecycleStatus.DRAFT, LifecycleStatus.VALIDATED
    ]
    assert events[-1].details["currency_unit"] == "IRR"


def test_blocked_analysis_cannot_create_order(tmp_path):
    rec = record()
    blocked = analyze_ipo_offer(
        rec,
        available_capital=Decimal("1000000"),
        user_capital_limit=Decimal("500000"),
        buying_power=Decimal("400000"),
        capital_currency_unit=CurrencyUnit.IRT,
        now=NOW,
        max_source_age=timedelta(hours=2),
    )
    ledger = SQLiteOrderLedger(str(tmp_path / "orders.db"))
    with pytest.raises(OrderPreparationError, match="blocked"):
        prepare(ledger, result=blocked, rec=rec)
    assert ledger.history("ipo1-2026-12-07-user1") == ()


def test_symbol_mismatch_is_rejected(tmp_path):
    rec = record()
    valid = analysis(rec)
    wrong = type(valid)(
        status=valid.status,
        symbol="OTHER",
        currency_unit=valid.currency_unit,
        suggested_quantity=valid.suggested_quantity,
        estimated_order_value=valid.estimated_order_value,
        available_capital=valid.available_capital,
        effective_budget=valid.effective_budget,
        reasons=valid.reasons,
    )
    ledger = SQLiteOrderLedger(str(tmp_path / "orders.db"))
    with pytest.raises(OrderPreparationError, match="symbol"):
        prepare(ledger, result=wrong, rec=rec)


def test_tampered_estimated_value_is_rejected(tmp_path):
    rec = record()
    valid = analysis(rec)
    altered = type(valid)(
        status=valid.status,
        symbol=valid.symbol,
        currency_unit=valid.currency_unit,
        suggested_quantity=valid.suggested_quantity,
        estimated_order_value=Decimal("1"),
        available_capital=valid.available_capital,
        effective_budget=valid.effective_budget,
        reasons=valid.reasons,
    )
    ledger = SQLiteOrderLedger(str(tmp_path / "orders.db"))
    with pytest.raises(OrderPreparationError, match="does not match"):
        prepare(ledger, result=altered, rec=rec)


def test_risk_limit_failure_does_not_persist_draft(tmp_path):
    ledger = SQLiteOrderLedger(str(tmp_path / "orders.db"))
    restrictive = RiskLimits(
        max_capital=Decimal("100000"),
        max_quantity=100,
        min_price=Decimal("10000"),
        max_price=Decimal("15000"),
    )
    with pytest.raises(ValueError, match="capital limit"):
        prepare(ledger, risk_limits=restrictive)
    assert ledger.history("ipo1-2026-12-07-user1") == ()


def test_duplicate_intent_id_is_rejected(tmp_path):
    ledger = SQLiteOrderLedger(str(tmp_path / "orders.db"))
    prepare(ledger)
    with pytest.raises(OrderStoreError, match="Duplicate"):
        prepare(ledger)


def test_buying_power_is_rechecked_before_persistence(tmp_path):
    ledger = SQLiteOrderLedger(str(tmp_path / "orders.db"))
    with pytest.raises(ValueError, match="buying power"):
        prepare(ledger, buying_power=Decimal("100000"))
    assert ledger.history("ipo1-2026-12-07-user1") == ()
