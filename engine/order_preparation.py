"""Safe conversion of a reviewed IPO analysis into a persisted order draft.

This service validates and stores an order intent only. It never approves,
submits, retries, or cancels an order at a broker.
"""
from decimal import Decimal

from .ipo import estimate_order_value
from .ipo_analysis import IPOAnalysis, IPOAnalysisStatus
from .ipo_data import IPOOfferRecord
from .order_intent import OrderIntent, RiskLimits
from .order_store import (
    LifecycleStatus, OrderStoreError, SQLiteOrderLedger, StoredOrderIntent,
)


class OrderPreparationError(ValueError):
    """Raised when an analysis cannot safely become a persisted draft."""


def prepare_order_draft(
    analysis: IPOAnalysis,
    offer_record: IPOOfferRecord,
    *,
    intent_id: str,
    risk_limits: RiskLimits,
    buying_power: Decimal,
    ledger: SQLiteOrderLedger,
    actor: str = "ipo-analysis",
    audit_details: dict | None = None,
) -> StoredOrderIntent:
    """Validate an analysis result and persist it as DRAFT then VALIDATED."""
    if analysis.status is not IPOAnalysisStatus.READY_FOR_HUMAN_REVIEW:
        raise OrderPreparationError("IPO analysis is blocked from order preparation")
    if analysis.reasons:
        raise OrderPreparationError("Analysis contains unresolved risk flags")
    if analysis.symbol != offer_record.offer.symbol:
        raise OrderPreparationError("Analysis symbol does not match the offer record")
    if analysis.currency_unit != offer_record.currency_unit:
        raise OrderPreparationError("Analysis currency does not match the offer record")
    if analysis.suggested_quantity <= 0:
        raise OrderPreparationError("Suggested quantity must be positive")
    if not intent_id or not intent_id.strip():
        raise OrderPreparationError("A unique intent_id is required")
    if not actor or not actor.strip():
        raise OrderPreparationError("Actor is required")

    expected_value = estimate_order_value(
        offer_record.offer, analysis.suggested_quantity
    )
    if expected_value != analysis.estimated_order_value:
        raise OrderPreparationError("Analysis order value does not match the offer")
    if expected_value > analysis.effective_budget:
        raise OrderPreparationError("Analysis order value exceeds its effective budget")

    intent = OrderIntent(
        intent_id=intent_id,
        symbol=analysis.symbol,
        quantity=analysis.suggested_quantity,
        limit_price=offer_record.offer.offer_price,
    )
    intent.validate(risk_limits, buying_power)

    try:
        ledger.create(intent, actor=actor)
        return ledger.transition(
            intent_id,
            LifecycleStatus.DRAFT,
            LifecycleStatus.VALIDATED,
            actor=actor,
            reason="analysis_and_risk_limits_passed",
            details={
                "currency_unit": analysis.currency_unit.value,
                "estimated_order_value": str(expected_value),
                "source_reference": offer_record.source.source_reference,
                **(audit_details or {}),
            },
        )
    except OrderStoreError:
        # Keep persistence failures visible; never silently create a replacement ID.
        raise
