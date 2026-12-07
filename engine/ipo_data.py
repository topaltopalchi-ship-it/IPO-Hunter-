"""Validated, provenance-aware IPO offer imports.

No network access is performed here. Data must be supplied by an authorized
source or entered manually and remains blocked from order preparation unless
its provenance, verification status, and freshness pass the policy checks.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
import json
from typing import Any, Mapping

from .ipo import IPODataError, IPOOffer, calculate_order_quantity


class IPOImportError(IPODataError):
    """Raised when an imported offer or its provenance is invalid."""


class CurrencyUnit(str, Enum):
    IRR = "IRR"
    IRT = "IRT"


class SourceKind(str, Enum):
    OFFICIAL = "official"
    BROKER_DISPLAYED = "broker_displayed"
    MANUAL = "manual"


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    CONFLICTED = "conflicted"


def _aware_datetime(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise IPOImportError(f"{field} must be an ISO-8601 datetime string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise IPOImportError(f"{field} is not a valid ISO-8601 datetime") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise IPOImportError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def _decimal_string(value: Any, field: str) -> Decimal:
    if not isinstance(value, str) or not value.strip():
        raise IPOImportError(f"{field} must be supplied as a decimal string")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise IPOImportError(f"{field} is not a valid decimal") from exc
    if not result.is_finite() or result <= 0:
        raise IPOImportError(f"{field} must be a finite positive value")
    return result


@dataclass(frozen=True)
class SourceMetadata:
    source_name: str
    source_reference: str
    published_at: datetime
    retrieved_at: datetime
    source_kind: SourceKind
    verification_status: VerificationStatus
    reviewer_reference: str | None = None

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "SourceMetadata":
        try:
            source_kind = SourceKind(data.get("source_kind"))
            verification = VerificationStatus(data.get("verification_status"))
        except (ValueError, TypeError) as exc:
            raise IPOImportError("Unknown source_kind or verification_status") from exc
        published = _aware_datetime(data.get("published_at"), "published_at")
        retrieved = _aware_datetime(data.get("retrieved_at"), "retrieved_at")
        if retrieved < published:
            raise IPOImportError("retrieved_at cannot be earlier than published_at")
        name = data.get("source_name")
        reference = data.get("source_reference")
        if not isinstance(name, str) or not name.strip():
            raise IPOImportError("source_name is required")
        if not isinstance(reference, str) or not reference.strip():
            raise IPOImportError("source_reference is required")
        reviewer = data.get("reviewer_reference")
        if reviewer is not None and not isinstance(reviewer, str):
            raise IPOImportError("reviewer_reference must be a string")
        return cls(
            source_name=name.strip(),
            source_reference=reference.strip(),
            published_at=published,
            retrieved_at=retrieved,
            source_kind=source_kind,
            verification_status=verification,
            reviewer_reference=reviewer,
        )


@dataclass(frozen=True)
class IPOOfferRecord:
    offer: IPOOffer
    currency_unit: CurrencyUnit
    source: SourceMetadata

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "IPOOfferRecord":
        if not isinstance(data, Mapping):
            raise IPOImportError("Offer payload must be an object")
        try:
            unit = CurrencyUnit(data.get("currency_unit"))
        except (ValueError, TypeError) as exc:
            raise IPOImportError("currency_unit must be IRR or IRT") from exc
        symbol = data.get("symbol")
        if not isinstance(symbol, str) or not symbol.strip():
            raise IPOImportError("symbol is required")
        price = _decimal_string(data.get("offer_price"), "offer_price")
        maximum = data.get("max_quantity_per_person")
        minimum = data.get("minimum_quantity", 1)
        if isinstance(maximum, bool) or not isinstance(maximum, int):
            raise IPOImportError("max_quantity_per_person must be an integer")
        if isinstance(minimum, bool) or not isinstance(minimum, int):
            raise IPOImportError("minimum_quantity must be an integer")
        source_data = data.get("source")
        if not isinstance(source_data, Mapping):
            raise IPOImportError("source metadata object is required")
        try:
            offer = IPOOffer(
                symbol=symbol.strip(),
                offer_price=price,
                max_quantity_per_person=maximum,
                minimum_quantity=minimum,
            )
        except IPODataError as exc:
            raise IPOImportError(str(exc)) from exc
        return cls(
            offer=offer,
            currency_unit=unit,
            source=SourceMetadata.from_mapping(source_data),
        )

    def is_stale(self, now: datetime, max_age: timedelta) -> bool:
        if now.tzinfo is None or now.utcoffset() is None:
            raise IPOImportError("now must include a timezone")
        if max_age.total_seconds() < 0:
            raise IPOImportError("max_age cannot be negative")
        current = now.astimezone(timezone.utc)
        if self.source.retrieved_at > current:
            return True
        return current - self.source.retrieved_at > max_age

    def order_readiness(self, now: datetime, max_age: timedelta) -> tuple[bool, str]:
        if self.source.verification_status == VerificationStatus.CONFLICTED:
            return False, "source_conflicted"
        if self.source.verification_status != VerificationStatus.VERIFIED:
            return False, "source_not_verified"
        if self.source.source_kind != SourceKind.OFFICIAL:
            return False, "source_not_official"
        if self.is_stale(now, max_age):
            return False, "source_stale"
        return True, "ready_for_human_review"

    def to_order_offer(self, now: datetime, max_age: timedelta) -> IPOOffer:
        ready, reason = self.order_readiness(now, max_age)
        if not ready:
            raise IPOImportError(f"Offer is blocked from order preparation: {reason}")
        return self.offer

    def calculate_quantity(
        self,
        available_capital: Decimal,
        user_capital_limit: Decimal,
        capital_currency_unit: CurrencyUnit,
        now: datetime,
        max_age: timedelta,
    ) -> int:
        """Calculate only when source is ready and capital uses the same unit."""
        if capital_currency_unit != self.currency_unit:
            raise IPOImportError("Capital currency unit does not match offer currency unit")
        verified_offer = self.to_order_offer(now, max_age)
        return calculate_order_quantity(
            verified_offer, available_capital, user_capital_limit
        )


def load_offer_json(payload: str) -> IPOOfferRecord:
    """Parse one JSON offer document; monetary values must be quoted strings."""
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise IPOImportError("Invalid JSON document") from exc
    return IPOOfferRecord.from_mapping(data)
