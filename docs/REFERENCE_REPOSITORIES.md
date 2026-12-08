# Open-source reference review

Reviewed on 2026-12-08. These repositories are engineering references, not dependencies or endorsements. IPO-Hunter will adapt architectural ideas only; it will not copy code unless the exact license and compatibility are reviewed.

## Highest-value references

| Repository | Relevant strengths | What IPO-Hunter should learn | Cautions |
|---|---|---|---|
| [iranquant](https://github.com/dadjoyan/iranquant) | Async TSETMC/Codal client, typed validation, Codal table reconstruction, quant analytics, market watcher, Parquet cache, offline tests | Separate transport, normalization, analytics, streaming and cache; fail loudly on malformed payloads; event-driven market watcher | Public-source endpoints still need terms/permission review; scores remain heuristics |
| [tehran-market-data](https://github.com/Amir-Shokat/tehran-market-data) | TSETMC/FIPIRAN clients, paid Mabna provider, retries/backoff/rate limiting, fund panel, fake-session tests | Provider abstraction, incremental fund history, safe credential handling, per-instrument error reporting | Mabna needs a token; source reachability varies by network |
| [pytse-client](https://github.com/Glyphack/pytse-client) | Broad TSETMC history, quote, order book, trade detail, real/legal, symbol and filter data | Market field coverage and Persian symbol normalization | GPL-3.0: do not copy/embed without explicit license-compatibility review |
| [market-data-warehouse](https://github.com/amirmohamadazimi/market-data-warehouse) | Raw landing zone, idempotent upsert, corporate-action adjustment, SQL analytics, data-quality ERROR/WARN log | Preserve raw source evidence; separate fetch from load; maintain correction history and quality gates | Small documented universe; not proof of full-market production scale |
| [yfinance-ir](https://github.com/Fazel94/yfinance-ir) | TSETMC + Codal + TGJU + CPI; adjusted history, cross-asset comparison, replayed fixtures | Unified instrument API and macro/currency/gold context | README says TSETMC may require Iranian IP; public endpoints have no service-level guarantee |
| [tsetmc-mcp](https://github.com/sepehr071/tsetmc-mcp) | Typed read-only tools for quotes, movers, order book, history, indices and real/legal flows | Build narrow read-only market-data services before order capability | Current PolyForm Noncommercial license; no trading; license review before reuse |
| [tsetmc-gateway](https://github.com/Mehran-Amp/Iranian-Market-) | Read-only gateway, centralized polling, stale-data health, incremental changes | Centralize polling and expose freshness/health metadata | Legacy TSETMC interface is unofficial and may change; check source terms |
| [tsetmc-marketdata](https://github.com/alpha-lacrim/tsetmc-marketdata) | Async collector, daily/intraday data, source precision and missing values, collector/API separation | Preserve precision, separate daily close from last trade, pace polling, persist collector state | Companion service dependency and limited watchlist; verify license and source permissions |

## Architecture decisions for IPO-Hunter

1. Provider interfaces first: define MarketDataProvider and DisclosureProvider; implementations are replaceable. Public reachability does not imply official authorization.
2. Raw evidence plus normalized records: retain source, source reference, fetched/published timestamps, raw payload hash, parser version, currency unit and correction lineage.
3. Market calendar: use the Tehran exchange calendar and sessions, not weekday assumptions or a fixed calendar-day freshness rule.
4. Centralized polling: one collector per source, rate limits, bounded retries for safe reads, backoff, health checks and explicit stale status.
5. Data-quality gates: ERROR blocks downstream analysis; WARN remains visible and is never silently converted to zero or dropped.
6. Analytics separation: technical, fundamental, flow, macro/news and portfolio engines consume shared normalized contracts. Signals retain evidence and timestamps.
7. Backtesting discipline: include corporate actions, price limits, suspensions, liquidity, fees, slippage and out-of-sample evaluation. Heuristic scores are not probabilities.
8. Order execution boundary: read-only providers stay separate from a future broker adapter. Mofid integration requires current official documentation and explicit permission; no reverse-engineered endpoints or private app APIs.
9. License gate: GPL-3.0 and PolyForm Noncommercial code is not copied. MIT reuse still requires attribution and preservation of license notices.

## Next implementation sequence

- Add provider interfaces and canonical instrument/quote/bar/disclosure contracts.
- Add raw snapshot and normalized history storage with provenance and idempotent correction handling.
- Add exchange calendar and source-health/freshness checks.
- Implement offline fixture adapters first; evaluate live provider terms and network accessibility before connection.
- Add data-quality and replay tests before wiring analysis engines to live data.

This is a repository-level design review, not a security audit, legal opinion, or guarantee that an upstream source currently works or is authorized for automated use.