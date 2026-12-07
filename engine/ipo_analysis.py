"""Integrated, explainable IPO readiness analysis.

This is deterministic domain logic over caller-provided data. It does not
predict returns, fetch market data, or submit broker orders.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import Enum

from .ipo import IPODataError, calculate_order_quantity, estimate_order_value
from .ipo_data import CurrencyUnit, IPOOfferRecord


class IPOAnalysisStatus(str, Enum):
    BLOCKED = "blocked"
    READY_FOR_HUMAN_REVIEW = "ready_for_human_review"


@dataclass(frozen=True)
class IPOAnalysis:
    status: IPOAnalysisStatus
    symbol: str
    currency_unit: CurrencyUnit
    suggested_quantity: int
    estimated_order_value: Decimal
    available_capital: Decimal
    effective_budget: Decimal
    reasons: tuple[str, ...]

    @property
    def is_ready_for_human_review(self) -> bool:
        return self.status is IPOAnalysisStatus.READY_FOR_HUMAN_REVIEW


def _validate_money(value: Decimal, field: str) -> None:
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
        raise IPODataError(f"{field} must be a finite, non-negative Decimal")


def analyze_ipo_offer(
    record: IPOOfferRecord,
    *,
    available_capital: Decimal,
    user_capital_limit: Decimal,
    buying_power: Decimal,
    capital_currency_unit: CurrencyUnit,
    now: datetime,
    max_source_age: timedelta,
    additional_risk_flags: tuple[str, ...] = (),
) -> IPOAnalysis:
    """Combine source, currency, affordability, and risk gates.

    A ready result means only that the supplied data passes these local rules
    and may be shown for human review. It is not approval to submit an order.
    """
    _validate_money(available_capital, "available_capital")
    _validate_money(user_capital_limit, "user_capital_limit")
    _validate_money(buying_power, "buying_power")
    if not isinstance(additional_risk_flags, tuple) or any(
        not isinstance(flag, str) or not flag.strip()
        for flag in additional_risk_flags
    ):
        raise IPODataError("additional_risk_flags must be a tuple of non-empty strings")

    reasons: list[str] = []
    effective_budget = min(available_capital, user_capital_limit, buying_power)
    quantity = 0
    order_value = Decimal("0")

    if capital_currency_unit != record.currency_unit:
        reasons.append("currency_unit_mismatch")
    source_ready, source_reason = record.order_readiness(now, max_source_age)
    if not source_ready:
        reasons.append(source_reason)

    if not reasons:
        quantity = record.calculate_quantity(
            available_capital=available_capital,
            user_capital_limit=user_capital_limit,
            capital_currency_unit=capital_currency_unit,
            now=now,
            max_age=max_source_age,
        )
        if quantity == 0:
            reasons.append("affordable_quantity_below_minimum")
        else:
            order_value = estimate_order_value(record.offer, quantity)
            if order_value > buying_power:
                # Defensive check; quantity is also capped by effective budget below.
                reasons.append("insufficient_buying_power")

    # Recalculate against buying power so the suggested amount never exceeds it.
    if not reasons:
        budget = min(available_capital, user_capital_limit, buying_power)
        affordable = int(budget // record.offer.offer_price)
        quantity = min(affordable, record.offer.max_quantity_per_person)
        if quantity < record.offer.minimum_quantity:
            quantity = 0
            order_value = Decimal("0")
            reasons.append("affordable_quantity_below_minimum")
        else:
            order_value = estimate_order_value(record.offer, quantity)

    for flag in additional_risk_flags:
        normalized = flag.strip()
        if normalized not in reasons:
            reasons.append(normalized)

    status = (
        IPOAnalysisStatus.READY_FOR_HUMAN_REVIEW
        if not reasons and quantity > 0
        else IPOAnalysisStatus.BLOCKED
    )
    return IPOAnalysis(
        status=status,
        symbol=record.offer.symbol,
        currency_unit=record.currency_unit,
        suggested_quantity=quantity,
        estimated_order_value=order_value,
        available_capital=available_capital,
        effective_budget=effective_budget,
        reasons=tuple(reasons),
    )    if not reasons:
        quantity = calculate_order_quantity(
            record.offer, effective_budget, effective_budget
        )
        if quantity == 0:
            reasons.append("affordable_quantity_below_minimum")
        else:
            order_value = estimate_order_value(record.offer, quantity)

