from datetime import date, timedelta

import pytest

from engine.market_analysis import Candle, analyze_symbol, rank_market


def candles_for(closes, volumes=None):
    start = date(2026, 1, 1)
    volumes = volumes or [1000.0] * len(closes)
    rows = []
    previous = closes[0]
    for index, (close, volume) in enumerate(zip(closes, volumes)):
        rows.append(
            Candle(
                day=start + timedelta(days=index),
                open=previous,
                high=max(previous, close) * 1.01,
                low=min(previous, close) * 0.99,
                close=close,
                volume=volume,
            )
        )
        previous = close
    return rows


def test_analyze_symbol_returns_explainable_snapshot():
    closes = [100 + index * 1.5 for index in range(60)]
    rows = candles_for(closes)
    result = analyze_symbol("test1", rows, as_of=rows[-1].day)
    assert result.symbol == "TEST1"
    assert result.close == closes[-1]
    assert result.buy_score > result.sell_score
    assert result.buy_reasons


def test_rejects_stale_data():
    rows = candles_for([100 + index for index in range(40)])
    with pytest.raises(ValueError, match="stale"):
        analyze_symbol("TEST", rows, as_of=rows[-1].day + timedelta(days=10))


def test_rejects_non_chronological_candles():
    rows = candles_for([100 + index for index in range(40)])
    rows[10], rows[11] = rows[11], rows[10]
    with pytest.raises(ValueError, match="chronological"):
        analyze_symbol("TEST", rows, as_of=rows[-1].day)


def test_rejects_invalid_ohlcv():
    row = Candle(date(2026, 1, 1), 10, 9, 8, 10, 100)
    with pytest.raises(ValueError, match="High"):
        row.validate()


def test_rank_market_returns_only_qualified_candidates():
    up = analyze_symbol("UP", candles_for([100 + i * 2 for i in range(60)]),
                        as_of=date(2026, 3, 1))
    result = rank_market([up])
    assert result["buy_watch"] == [up]
    assert result["sell_review"] == []


def test_rank_market_rejects_duplicate_symbols():
    snapshot = analyze_symbol("UP", candles_for([100 + i for i in range(60)]),
                              as_of=date(2026, 3, 1))
    with pytest.raises(ValueError, match="Duplicate"):
        rank_market([snapshot, snapshot])


def test_rank_market_limit_must_be_positive():
    with pytest.raises(ValueError, match="positive"):
        rank_market([], limit=0)
