"""Fail-closed IPO execution gate; live broker dispatch is not implemented.

This module deliberately refuses all dispatch attempts until an official,
documented broker adapter and its authorization/reconciliation contract exist.
ARMED means approved and ready, not submitted. No latency or broker-acceptance
claim is made by this disabled coordinator.
"""
from dataclasses import dataclass
from datetime import datetime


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


class FastIPOCoordinator:
    """Validation-only coordinator. It has no live or simulated dispatcher."""

    def on_offer_started(
        self,
        order: PreparedIPOOrder,
        *,
        detected_at: datetime,
        dispatcher,
    ) -> None:
        """Reject every handoff while official broker integration is disabled."""
        if detected_at.tzinfo is None or detected_at.utcoffset() is None:
            raise FastIPOError("Trigger timestamp must be timezone-aware")
        if not order.validated or not order.source_verified or not order.user_approved:
            raise FastIPOError("Order must be validated, source-verified, and user-approved")
        if not order.armed:
            raise FastIPOError("Order must be explicitly ARMED before dispatch")
        # Intentionally do not invoke caller-supplied callbacks. A boolean supplied
        # by application code is not proof of broker authorization.
        raise FastIPOError(
            "Live broker dispatch is disabled until an official authorized adapter is implemented"
        )
