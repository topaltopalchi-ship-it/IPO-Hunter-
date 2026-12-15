"""Read-only, fail-closed gate for symbol-specific market-state events.

This module does not connect to a market-data provider or submit broker orders.
A provider adapter must authenticate/validate its source before constructing an event.
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from enum import Enum


class MarketStateError(ValueError):
    """Raised when a market-state event is structurally invalid."""


class MarketPhase(str, Enum):
    PRE_OPEN = "PRE_OPEN"
    OPENING_AUCTION = "OPENING_AUCTION"
    CONTINUOUS = "CONTINUOUS"
    HALTED = "HALTED"
    CLOSED = "CLOSED"
    UNKNOWN = "UNKNOWN"


class MarketGateDecision(str, Enum):
    WAITING = "WAITING"
    READY = "READY"
    BLOCKED = "BLOCKED"
    STALE = "STALE"
    UNTRUSTED_SOURCE = "UNTRUSTED_SOURCE"
    WRONG_SYMBOL = "WRONG_SYMBOL"
    WRONG_SESSION = "WRONG_SESSION"
    INVALID_TIME = "INVALID_TIME"


@dataclass(frozen=True)
class MarketStateEvent:
    event_id: str
    symbol: str
    session_date: date
    phase: MarketPhase
    observed_at: datetime
    source_id: str
    source_verified: bool
    order_entry_permitted: bool

    def __post_init__(self) -> None:
        if not self.event_id.strip() or not self.symbol.strip() or not self.source_id.strip():
            raise MarketStateError("Event ID, symbol, and source ID are required")
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise MarketStateError("Market event timestamp must be timezone-aware")


@dataclass(frozen=True)
class MarketGateResult:
    decision: MarketGateDecision
    reason: str
    event_id: str
    symbol: str


def evaluate_market_state(
    event: MarketStateEvent,
    *,
    expected_symbol: str,
    expected_session_date: date,
    approved_source_ids: frozenset[str],
    now: datetime,
    max_event_age: timedelta = timedelta(seconds=2),
    max_future_skew: timedelta = timedelta(milliseconds=500),
) -> MarketGateResult:
    """Return READY only for a fresh, trusted, permitted continuous-trading event.

    This is a read-only eligibility gate. It is not proof of broker acceptance,
    exchange queue entry, or fill. The caller must separately enforce approval,
    risk limits, one-shot dispatch, broker authorization, and order reconciliation.
    """
    if not isinstance(event, MarketStateEvent):
        raise MarketStateError("Only a MarketStateEvent from an approved provider can be evaluated")

    def result(decision: MarketGateDecision, reason: str) -> MarketGateResult:
        return MarketGateResult(decision, reason, event.event_id, event.symbol)

    if event.source_id.startswith("fixture:") or event.source_id == "MANUAL_SANITIZED_FIXTURE":
        return result(MarketGateDecision.UNTRUSTED_SOURCE, "Manual fixture data can never authorize a market-state trigger")

    if now.tzinfo is None or now.utcoffset() is None:
        return result(MarketGateDecision.INVALID_TIME, "Current time must be timezone-aware")
    if max_event_age < timedelta(0) or max_future_skew < timedelta(0):
        raise MarketStateError("Time tolerances cannot be negative")
    if event.symbol.strip().upper() != expected_symbol.strip().upper():
        return result(MarketGateDecision.WRONG_SYMBOL, "Event symbol does not match the approved order")
    if event.session_date != expected_session_date:
        return result(MarketGateDecision.WRONG_SESSION, "Event belongs to a different trading session")
    if not event.source_verified or event.source_id not in approved_source_ids:
        return result(MarketGateDecision.UNTRUSTED_SOURCE, "Market-state source is not verified and allowlisted")

    age = now.astimezone(timezone.utc) - event.observed_at.astimezone(timezone.utc)
    if age < -max_future_skew:
        return result(MarketGateDecision.INVALID_TIME, "Event timestamp is too far in the future")
    if age > max_event_age:
        return result(MarketGateDecision.STALE, "Market-state event is older than the allowed freshness limit")

    if event.phase in (MarketPhase.HALTED, MarketPhase.CLOSED, MarketPhase.UNKNOWN):
        return result(MarketGateDecision.BLOCKED, f"Symbol phase {event.phase.value} does not permit dispatch")
    if event.phase is not MarketPhase.CONTINUOUS:
        return result(MarketGateDecision.WAITING, f"Waiting for continuous trading; current phase is {event.phase.value}")
    if not event.order_entry_permitted:
        return result(MarketGateDecision.BLOCKED, "The source does not confirm that order entry is permitted")

    return result(MarketGateDecision.READY, "Fresh trusted event confirms permitted continuous trading")
