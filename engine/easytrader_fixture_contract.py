"""Fixture-only parser for manually supplied, sanitized EasyTrader examples.

This module is deliberately not a broker adapter:
- no network, HTTP client, browser, login, cookies, or tokens;
- no account data access and no order submission;
- parsed values are marked as fixtures and can never authorize trading.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping


class EasyTraderFixtureError(ValueError):
    """Raised when a manual fixture is malformed, stale, or mismatched."""


@dataclass(frozen=True)
class EasyTraderQuoteFixture:
    symbol: str
    last_price: Decimal
    observed_at: datetime
    origin: str = "MANUAL_SANITIZED_FIXTURE"
    live_trading_eligible: bool = False


def _parse_timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise EasyTraderFixtureError("observed_at must be a non-empty ISO-8601 string")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise EasyTraderFixtureError("observed_at is not a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise EasyTraderFixtureError("observed_at must include a timezone offset")
    return parsed.astimezone(timezone.utc)


def parse_quote_fixture(
    payload: Mapping[str, Any],
    *,
    expected_symbol: str,
    now: datetime,
    max_age: timedelta = timedelta(seconds=2),
    max_future_skew: timedelta = timedelta(milliseconds=500),
) -> EasyTraderQuoteFixture:
    """Parse a manually supplied quote example; never fetch or authorize anything."""
    if not isinstance(payload, Mapping):
        raise EasyTraderFixtureError("Fixture payload must be a mapping")
    if not isinstance(expected_symbol, str) or not expected_symbol.strip():
        raise EasyTraderFixtureError("expected_symbol is required")
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise EasyTraderFixtureError("now must be timezone-aware")
    if max_age < timedelta(0) or max_future_skew < timedelta(0):
        raise EasyTraderFixtureError("Time tolerances cannot be negative")

    symbol = payload.get("symbol")
    if not isinstance(symbol, str) or not symbol.strip():
        raise EasyTraderFixtureError("symbol must be a non-empty string")
    normalized_symbol = symbol.strip().upper()
    if normalized_symbol != expected_symbol.strip().upper():
        raise EasyTraderFixtureError("Fixture symbol does not match the approved symbol")

    raw_price = payload.get("last_price")
    if isinstance(raw_price, bool) or raw_price is None:
        raise EasyTraderFixtureError("last_price must be a positive decimal value")
    try:
        price = Decimal(str(raw_price))
    except (InvalidOperation, ValueError) as exc:
        raise EasyTraderFixtureError("last_price is not a valid decimal value") from exc
    if not price.is_finite() or price <= 0:
        raise EasyTraderFixtureError("last_price must be finite and greater than zero")

    observed_at = _parse_timestamp(payload.get("observed_at"))
    age = now.astimezone(timezone.utc) - observed_at
    if age < -max_future_skew:
        raise EasyTraderFixtureError("Fixture timestamp is too far in the future")
    if age > max_age:
        raise EasyTraderFixtureError("Fixture is stale")

    return EasyTraderQuoteFixture(
        symbol=normalized_symbol,
        last_price=price,
        observed_at=observed_at,
    )
