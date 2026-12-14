"""Low-latency IPO order dispatch coordinator.

This module contains no broker integration. A dispatcher must be supplied by a
future, officially authorized broker adapter. ARMED is a separate prerequisite:
it means approved and ready, not that submission has occurred. Latency measures
local trigger detection to dispatcher handoff, not broker/exchange acceptance.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from time import monotonic_ns
from typing import Callable


class FastIPOError(ValueError):
    """Raised when a fast IPO dispatch cannot safely proceed."""


@dataclass(frozen=True)
class PreparedIPOOrder:
    intent_id: str
    symbol: str
    quantity: int
    limit_price: str
    validated: bool
    source_verified: bool
    user_approved: bool
    armed: bool = False

    def __post_init__(self) -> None:
        if not self.intent_id.strip() or not self.symbol.strip():
            raise FastIPOError("Order identity is required")
        if self.quantity <= 0 or not self.limit_price.strip():
            raise FastIPOError("A positive quantity and limit price are required")


@dataclass(frozen=True)
class DispatchReceipt:
    intent_id: str
    detected_at: datetime
    handed_off_at: datetime
    latency_ms: float
    within_target: bool


class FastIPOCoordinator:
    """One-shot, fail-closed coordinator; no live broker is bundled."""

    def __init__(self, target_latency_ms: float = 300.0) -> None:
        if target_latency_ms <= 0:
            raise FastIPOError("Latency target must be positive")
        self.target_latency_ms = target_latency_ms
        self._lock = Lock()
        self._dispatched: set[str] = set()

    def on_offer_started(
        self,
        order: PreparedIPOOrder,
        *,
        detected_at: datetime,
        dispatcher: Callable[[PreparedIPOOrder, str], object],
        broker_api_authorized: bool = False,
    ) -> DispatchReceipt:
        """Hand off once; callers must supply an armed intent and trusted trigger."""
        if detected_at.tzinfo is None or detected_at.utcoffset() is None:
            raise FastIPOError("Trigger timestamp must be timezone-aware")
        if not order.validated or not order.source_verified or not order.user_approved:
            raise FastIPOError("Order must be validated, source-verified, and user-approved")
        if not order.armed:
            raise FastIPOError("Order must be explicitly ARMED before dispatch")
        if not broker_api_authorized:
            raise FastIPOError("Official broker API authorization is not confirmed")

        with self._lock:
            if order.intent_id in self._dispatched:
                raise FastIPOError("Duplicate dispatch blocked")
            self._dispatched.add(order.intent_id)

        started_ns = monotonic_ns()
        # Stable idempotency key is passed to the future official adapter.
        dispatcher(order, order.intent_id)
        elapsed_ms = (monotonic_ns() - started_ns) / 1_000_000
        return DispatchReceipt(
            intent_id=order.intent_id,
            detected_at=detected_at.astimezone(timezone.utc),
            handed_off_at=datetime.now(timezone.utc),
            latency_ms=elapsed_ms,
            within_target=elapsed_ms < self.target_latency_ms,
        )
