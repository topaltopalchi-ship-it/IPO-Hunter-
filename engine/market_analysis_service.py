"""Fail-closed bridge from persisted market data to technical analysis."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from .market_analysis import Candle, TechnicalSnapshot, analyze_symbol
from .market_data import MarketDataError, MarketDataStore


@dataclass(frozen=True)
class MarketAnalysisResult:
    instrument_id: str
    freshness: dict[str, Any]
    technical: TechnicalSnapshot


class MarketAnalysisService:
    """Load, freshness-check, and analyze one instrument from the canonical store.

    The caller supplies market_date explicitly in the exchange's local calendar.
    It is intentionally not derived from a UTC timestamp or the device timezone.
    """

    def __init__(self, store: MarketDataStore) -> None:
        self.store = store

    def analyze(
        self,
        instrument_id: str,
        symbol: str,
        *,
        as_of: datetime,
        market_date: date,
        max_age: timedelta,
        max_age_days: int = 4,
    ) -> MarketAnalysisResult:
        if not isinstance(instrument_id, str) or not instrument_id.strip():
            raise MarketDataError("instrument_id is required")
        if not isinstance(symbol, str) or not symbol.strip():
            raise MarketDataError("symbol is required")
        if not isinstance(market_date, date) or isinstance(market_date, datetime):
            raise MarketDataError("market_date must be an exchange-local date")
        if isinstance(max_age_days, bool) or not isinstance(max_age_days, int) or max_age_days < 0:
            raise MarketDataError("max_age_days must be a non-negative integer")

        # Never trust a caller-supplied ticker label over the canonical catalogue.
        instrument = self.store.get_instrument(instrument_id)
        if instrument is None:
            raise MarketDataError(f"Unknown instrument: {instrument_id}")
        if not instrument["active"]:
            raise MarketDataError(f"Inactive instrument cannot be analyzed: {instrument_id}")
        if instrument["symbol"].strip() != symbol.strip():
            raise MarketDataError(
                f"Symbol mismatch for {instrument_id}: expected {instrument['symbol']!r}"
            )

        # Retrieval freshness and exchange-calendar age are separate gates.
        freshness = self.store.require_fresh_data(
            instrument_id, as_of=as_of, max_age=max_age
        )
        stored = self.store.get_daily_bars(instrument_id)
        if not stored:
            raise MarketDataError(f"No daily candles are available for {instrument_id}")

        # A unit change (e.g. IRR to IRT) inside the lookback series makes
        # price indicators incomparable. Fail closed instead of mixing scales.
        price_units = {row["price_unit"] for row in stored}
        if len(price_units) != 1:
            raise MarketDataError(
                f"Mixed price units for {instrument_id}: {sorted(price_units)}"
            )

        candles = [
            Candle(
                day=date.fromisoformat(row["trading_day"]),
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row["volume"]),
            )
            for row in stored
        ]
        try:
            technical = analyze_symbol(
                symbol,
                candles,
                as_of=market_date,
                max_age_days=max_age_days,
            )
        except ValueError as exc:
            raise MarketDataError(f"Technical analysis blocked: {exc}") from exc

        return MarketAnalysisResult(
            instrument_id=instrument_id,
            freshness=freshness,
            technical=technical,
        )
