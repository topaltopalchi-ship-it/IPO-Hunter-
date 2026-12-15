# Market Intelligence Engine

## Product scope

IPO-Hunter is a private, single-user research and decision-support application for
Iranian equities and IPOs. The market-analysis layer is separate from broker
execution. It must not infer that a technical score is a guaranteed return.

## First implemented foundation

`engine/market_analysis.py` provides deterministic analysis for normalized daily
OHLCV candles:

- Input validation for positive finite OHLC values, volume, candle ranges, and
  strict chronological ordering.
- Stale-data rejection (default maximum age: four calendar days; callers should
  configure exchange-calendar-aware freshness once a trusted calendar is available).
- SMA20/SMA50, EMA12/EMA26, RSI14, MACD/signal, and relative volume.
- Explainable buy-watch and sell-review scores with reason strings.
- Candidate ranking capped by caller-selected limit.

The initial scores are research heuristics, not calibrated probabilities. They
must not be presented as expected returns, confidence percentages, or standalone
trade instructions. The ranking deliberately allows fewer than three candidates.

## Planned engines

1. Market data ingestion: authorized exchange/vendor adapters, raw payload archive,
   normalized OHLCV, source provenance, timestamps, corrections, and freshness.
2. Technical analysis: multi-timeframe indicators, trend/regime detection, support
   and resistance, volatility, volume confirmation, and pattern features.
3. Order-flow analytics: trade value/volume, buyer/seller strength, and real-money
   flow only where the provider supplies reliable definitions.
4. Fundamental analysis: audited financial statements, corporate actions,
   valuation, earnings quality, debt, and sector-relative metrics.
5. News intelligence: source reliability, deduplication, event classification,
   entity mapping, sentiment/context, and citation to original source.
6. Macro intelligence: gold, oil, FX, rates, inflation, policy announcements,
   and explicit mapping from macro events to exposed Iranian sectors.
7. Ranking and portfolio: out-of-sample calibrated ranking, user holdings, position
   sizing, liquidity constraints, and risk budget.
8. Backtesting: point-in-time data, survivorship-bias controls, corporate-action
   adjustment, transaction costs, price limits, liquidity, slippage, and walk-forward
   validation.
9. IPO analysis: offer terms, issuer financials, valuation, allocation rules, and
   post-listing monitoring.
10. Broker adapter: Mofid integration only if current official documentation and
    authorization are obtained. No undocumented/private endpoint or credential
    automation is permitted.

## Daily recommendation contract

The system may show up to three buy-watch candidates and up to three sell-review
candidates. It must show fewer when filters do not qualify enough symbols. Sell
review means review/reduce/exit an existing holding; it is not short selling.
Every displayed candidate must include data timestamp, source, score components,
reason codes, invalidation conditions, and risk notes.

## Release gates

- No ranking from stale, incomplete, conflicting, or unlicensed data.
- No claims of guaranteed performance or uncalibrated probability.
- Backtests must use point-in-time data and include costs and realistic execution
  constraints before a strategy is considered for paper trading.
- Live orders remain disabled until broker authorization, secure authentication,
  idempotency, reconciliation, user-defined limits, and staged testing are complete.
