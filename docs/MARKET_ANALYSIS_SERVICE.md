# Market analysis service

This service connects the canonical SQLite market-data store to the technical
analysis engine. It is the first end-to-end analysis path over persisted data.

## Execution gates

1. The caller supplies the exchange-local `market_date`; the service never
   derives a Tehran trading date from UTC or the device timezone.
2. The latest stored source snapshot must pass the explicit retrieval freshness
   gate (`max_age`).
3. The technical engine independently rejects future or old trading bars using
   `max_age_days`.
4. At least 30 strictly chronological daily candles must exist.
5. Any failed gate raises `MarketDataError`; no partial score is returned.

## Example

```python
from datetime import date, datetime, timedelta, timezone
from engine.market_data import MarketDataStore
from engine.market_analysis_service import MarketAnalysisService

store = MarketDataStore("data/market.sqlite3")
result = MarketAnalysisService(store).analyze(
    "stable-instrument-id",
    "SYMBOL",
    as_of=datetime.now(timezone.utc),
    market_date=date(2026, 12, 9),  # verified exchange-local date from caller
    max_age=timedelta(minutes=30),
    max_age_days=4,
)
print(result.technical.buy_score, result.technical.sell_score)
```

## Limitations

- The service consumes daily bars only; it does not fetch live data.
- The symbol label must be resolved by the caller from a verified catalogue.
- Price values are converted from stored Decimal strings to float for indicator
  calculations; this is appropriate for relative technical indicators, not
  for order-price or money arithmetic.
- It does not adjust historical prices for dividends, capital increases, or
  other corporate actions. Such data must be normalized before production
  investment decisions.
- Technical scores remain heuristic research signals, not calibrated
  probabilities or automatic buy/sell instructions.
- No broker API or order submission is called.
