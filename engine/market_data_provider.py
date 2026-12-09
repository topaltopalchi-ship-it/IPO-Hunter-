"""Provider-neutral ingestion boundary for authorized market-data sources.

This module performs no HTTP requests and contains no source-specific scraping.
Concrete adapters must be separately reviewed and explicitly allowlisted.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Mapping, Protocol, Sequence

from .market_data import (
    DailyBar,
    IngestResult,
    Instrument,
    MarketDataError,
    MarketDataStore,
    SourceProvenance,
)


class ProviderError(ValueError):
    """Provider contract, authorization, or snapshot validation failure."""


@dataclass(frozen=True)
class MarketDataSnapshot:
    source: SourceProvenance
    instruments: tuple[Instrument, ...]
    daily_bars: tuple[DailyBar, ...]
    raw_payload: Mapping[str, Any] | list[Any]

    def validate(self, provider_name: str) -> None:
        self.source.validate()
        if self.source.source_name != provider_name:
            raise ProviderError("Snapshot source does not match provider identity")

        instrument_ids: set[str] = set()
        codes: set[str] = set()
        for instrument in self.instruments:
            instrument.validate()
            if instrument.instrument_id in instrument_ids:
                raise ProviderError("Snapshot contains duplicate instrument IDs")
            instrument_ids.add(instrument.instrument_id)
            if instrument.ins_code:
                if instrument.ins_code in codes:
                    raise ProviderError("Snapshot contains duplicate instrument codes")
                codes.add(instrument.ins_code)

        bar_keys: set[tuple[str, date]] = set()
        for bar in self.daily_bars:
            bar.validate()
            if bar.source != self.source:
                raise ProviderError("Every bar must use snapshot provenance")
            key = (bar.instrument_id, bar.trading_day)
            if key in bar_keys:
                raise ProviderError("Snapshot contains duplicate instrument/day bars")
            bar_keys.add(key)
            if instrument_ids and bar.instrument_id not in instrument_ids:
                raise ProviderError("Bar instrument is absent from snapshot instrument set")


class MarketDataProvider(Protocol):
    """Minimal interface implemented by a reviewed, authorized provider adapter."""

    @property
    def name(self) -> str:
        """Stable source identity used by provenance and allowlisting."""

    def fetch_snapshot(
        self, *, start_day: date, end_day: date
    ) -> MarketDataSnapshot:
        """Fetch one bounded snapshot using the provider's authorized interface."""


@dataclass(frozen=True)
class ProviderIngestionResult:
    provider_name: str
    instruments_seen: int
    bars_seen: int
    ingestion: IngestResult


class MarketDataIngestionService:
    """Validate, allowlist, and persist provider snapshots; fail closed by default."""

    def __init__(
        self,
        store: MarketDataStore,
        *,
        allowed_provider_names: Sequence[str] = (),
    ) -> None:
        self.store = store
        self.allowed_provider_names = frozenset(
            name.strip() for name in allowed_provider_names
            if isinstance(name, str) and name.strip()
        )

    def ingest(
        self,
        provider: MarketDataProvider,
        *,
        start_day: date,
        end_day: date,
    ) -> ProviderIngestionResult:
        name = provider.name
        if not isinstance(name, str) or not name.strip():
            raise ProviderError("Provider name is required")
        if name not in self.allowed_provider_names:
            raise ProviderError(f"Provider is not allowlisted: {name}")
        if not isinstance(start_day, date) or isinstance(start_day, datetime):
            raise ProviderError("start_day must be a date, not a datetime")
        if not isinstance(end_day, date) or isinstance(end_day, datetime):
            raise ProviderError("end_day must be a date, not a datetime")
        if start_day > end_day:
            raise ProviderError("start_day cannot be after end_day")

        snapshot = provider.fetch_snapshot(start_day=start_day, end_day=end_day)
        if not isinstance(snapshot, MarketDataSnapshot):
            raise ProviderError("Provider must return MarketDataSnapshot")
        snapshot.validate(name)
        for bar in snapshot.daily_bars:
            if not start_day <= bar.trading_day <= end_day:
                raise ProviderError("Provider returned a bar outside requested date range")

        try:
            self.store.upsert_instruments(snapshot.instruments)
            result = self.store.ingest_daily_bars(
                snapshot.daily_bars,
                raw_payload=snapshot.raw_payload,
                source=snapshot.source,
            )
        except MarketDataError as exc:
            raise ProviderError(str(exc)) from exc

        return ProviderIngestionResult(
            provider_name=name,
            instruments_seen=len(snapshot.instruments),
            bars_seen=len(snapshot.daily_bars),
            ingestion=result,
        )
