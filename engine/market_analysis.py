"""Deterministic, explainable technical analysis for Iranian listed equities.

This module intentionally consumes normalized OHLCV candles only. It does not
fetch market data, make broker calls, or submit orders.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from math import isfinite
from typing import Iterable, Sequence


@dataclass(frozen=True)
class Candle:
    day: date
    open: float
    high: float
    low: float
    close: float
    volume: float

    def validate(self) -> None:
        values = (self.open, self.high, self.low, self.close, self.volume)
        if not all(isfinite(value) for value in values):
            raise ValueError("Candle values must be finite")
        if min(self.open, self.high, self.low, self.close) <= 0:
            raise ValueError("OHLC prices must be positive")
        if self.volume < 0:
            raise ValueError("Volume cannot be negative")
        if self.high < max(self.open, self.close, self.low):
            raise ValueError("High is inconsistent with OHLC values")
        if self.low > min(self.open, self.close, self.high):
            raise ValueError("Low is inconsistent with OHLC values")


@dataclass(frozen=True)
class TechnicalSnapshot:
    symbol: str
    as_of: date
    close: float
    sma20: float | None
    sma50: float | None
    ema12: float | None
    ema26: float | None
    rsi14: float | None
    macd: float | None
    macd_signal: float | None
    average_volume20: float | None
    volume_ratio: float | None
    buy_score: float
    sell_score: float
    buy_reasons: tuple[str, ...]
    sell_reasons: tuple[str, ...]


def _sma(values: Sequence[float], period: int) -> float | None:
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def _ema_series(values: Sequence[float], period: int) -> list[float]:
    if not values:
        return []
    alpha = 2 / (period + 1)
    result = [values[0]]
    for value in values[1:]:
        result.append(alpha * value + (1 - alpha) * result[-1])
    return result


def _rsi(values: Sequence[float], period: int = 14) -> float | None:
    if len(values) <= period:
        return None
    changes = [values[i] - values[i - 1] for i in range(1, len(values))]
    gains = [max(change, 0.0) for change in changes]
    losses = [max(-change, 0.0) for change in changes]
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for gain, loss in zip(gains[period:], losses[period:]):
        avg_gain = ((period - 1) * avg_gain + gain) / period
        avg_loss = ((period - 1) * avg_loss + loss) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    relative_strength = avg_gain / avg_loss
    return 100 - (100 / (1 + relative_strength))


def analyze_symbol(
    symbol: str,
    candles: Iterable[Candle],
    *,
    as_of: date | None = None,
    max_age_days: int = 4,
) -> TechnicalSnapshot:
    """Analyze one symbol; reject malformed, stale, or insufficient input."""
    if not symbol or not symbol.strip():
        raise ValueError("Symbol is required")
    rows = list(candles)
    if len(rows) < 30:
        raise ValueError("At least 30 daily candles are required")
    for row in rows:
        row.validate()
    if any(rows[i].day >= rows[i + 1].day for i in range(len(rows) - 1)):
        raise ValueError("Candles must be strictly chronological")
    today = as_of or datetime.now(timezone.utc).date()
    age = (today - rows[-1].day).days
    if age < 0:
        raise ValueError("Latest candle cannot be in the future")
    if age > max_age_days:
        raise ValueError("Market data is stale")

    closes = [row.close for row in rows]
    volumes = [row.volume for row in rows]
    ema12_series = _ema_series(closes, 12)
    ema26_series = _ema_series(closes, 26)
    macd_series = [a - b for a, b in zip(ema12_series, ema26_series)]
    macd_signal_series = _ema_series(macd_series, 9)
    sma20 = _sma(closes, 20)
    sma50 = _sma(closes, 50)
    average_volume20 = _sma(volumes, 20)
    volume_ratio = (
        volumes[-1] / average_volume20
        if average_volume20 and average_volume20 > 0
        else None
    )
    rsi14 = _rsi(closes)
    macd = macd_series[-1]
    macd_signal = macd_signal_series[-1]

    buy_score = 0.0
    sell_score = 0.0
    buy_reasons: list[str] = []
    sell_reasons: list[str] = []
    close = closes[-1]

    if sma20 is not None:
        if close > sma20:
            buy_score += 20
            buy_reasons.append("Close is above the 20-day average")
        else:
            sell_score += 15
            sell_reasons.append("Close is below the 20-day average")
    if sma50 is not None:
        if close > sma50:
            buy_score += 15
            buy_reasons.append("Close is above the 50-day average")
        else:
            sell_score += 15
            sell_reasons.append("Close is below the 50-day average")
    if ema12_series[-1] > ema26_series[-1]:
        buy_score += 15
        buy_reasons.append("EMA12 is above EMA26")
    else:
        sell_score += 15
        sell_reasons.append("EMA12 is below EMA26")
    if macd > macd_signal:
        buy_score += 15
        buy_reasons.append("MACD is above its signal line")
    else:
        sell_score += 15
        sell_reasons.append("MACD is below its signal line")
    if rsi14 is not None:
        if 50 <= rsi14 <= 70:
            buy_score += 15
            buy_reasons.append("RSI indicates positive momentum without an extreme reading")
        elif rsi14 < 35:
            buy_score += 5
            sell_score += 5
            buy_reasons.append("RSI is weak; a reversal is unconfirmed")
        elif rsi14 > 75:
            sell_score += 15
            sell_reasons.append("RSI is in an overbought range")
    if volume_ratio is not None and volume_ratio >= 1.5:
        if close >= rows[-2].close:
            buy_score += 20
            buy_reasons.append("Higher-than-average volume accompanies a non-declining close")
        else:
            sell_score += 20
            sell_reasons.append("Higher-than-average volume accompanies a declining close")

    return TechnicalSnapshot(
        symbol=symbol.strip().upper(),
        as_of=rows[-1].day,
        close=close,
        sma20=sma20,
        sma50=sma50,
        ema12=ema12_series[-1],
        ema26=ema26_series[-1],
        rsi14=rsi14,
        macd=macd,
        macd_signal=macd_signal,
        average_volume20=average_volume20,
        volume_ratio=volume_ratio,
        buy_score=min(100.0, buy_score),
        sell_score=min(100.0, sell_score),
        buy_reasons=tuple(buy_reasons),
        sell_reasons=tuple(sell_reasons),
    )


def rank_market(
    snapshots: Iterable[TechnicalSnapshot], *, limit: int = 3
) -> dict[str, list[TechnicalSnapshot]]:
    """Return buy-watch and sell-review candidates, not automatic trade orders."""
    if limit < 1:
        raise ValueError("limit must be positive")
    rows = list(snapshots)
    symbols = [row.symbol for row in rows]
    if len(symbols) != len(set(symbols)):
        raise ValueError("Duplicate symbols are not allowed")
    buy = sorted(
        (row for row in rows if row.buy_score >= 60 and row.buy_score > row.sell_score),
        key=lambda row: (row.buy_score - row.sell_score, row.buy_score),
        reverse=True,
    )
    sell = sorted(
        (row for row in rows if row.sell_score >= 60 and row.sell_score > row.buy_score),
        key=lambda row: (row.sell_score - row.buy_score, row.sell_score),
        reverse=True,
    )
    return {"buy_watch": buy[:limit], "sell_review": sell[:limit]}
