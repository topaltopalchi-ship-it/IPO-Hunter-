# Market Data Core

## Scope

The first Market Data Core milestone is an offline-first contract and persistence
foundation. It intentionally does not connect to TSETMC, Codal, TGJU, FIPIRAN,
Mabna, Mofid, or any other remote service.

## Canonical records

- `Instrument`: stable internal ID, Persian symbol, market, optional TSETMC instrument
  code/ISIN, sector and active status.
- `DailyBar`: OHLC, volume, optional traded value, explicit IRR/IRT unit, trading
  date and source provenance.
- `SourceProvenance`: source name/reference, retrieval/publication timestamps and
  parser version. Timestamps must be timezone-aware.
- `QualityIssue`: severity, machine-readable code, explanation and optional
  instrument/date context.

Monetary values are represented with `Decimal`; never infer Rial/Toman from
magnitude. Convert units only in an explicit, separately tested conversion layer.

## Persistence behavior

`MarketDataStore` uses SQLite and creates four tables:

1. `instruments`: canonical instrument master.
2. `raw_snapshots`: immutable source payload evidence, SHA-256 fingerprint and
   source/parser metadata.
3. `daily_bars`: canonical daily OHLCV keyed by instrument and trading date.
4. `data_quality_log`: warnings emitted when a source revises an existing bar.

Ingestion is idempotent for an identical source reference and payload. Repeated
bars do not create duplicate rows. When a source revises a previously stored bar,
the canonical value is updated and a `historical_value_revised` warning is logged.
The raw snapshot remains available for audit.

## Quality and safety rules

- Unknown instruments, invalid OHLC, negative volume, invalid currency units,
  missing provenance and timezone-naive timestamps are rejected.
- Raw payload and normalized records are stored separately.
- No missing value is silently replaced with zero.
- A warning is visible; an error must block downstream analysis in the future
  orchestration layer.
- This initial module validates structural correctness. Exchange-specific rules
  such as price limits, trading calendar, suspension state, corporate actions and
  source freshness windows are subsequent milestones.
- The store is not yet a multi-process production database. SQLite is suitable
  for the first local/test milestone; a managed database migration requires a
  separate schema and operational review.

## Provider boundary

Future live adapters must implement the canonical contracts and be reviewed for
source terms, documented access, rate limits, network constraints and data rights.
Publicly reachable or reverse-engineered endpoints are not automatically approved.
No broker credentials or order endpoints belong in this read-only data layer.

## Test strategy

The tests use synthetic fixtures only and cover insertion, replay/idempotency,
source revisions, provenance validation, instrument identity and invalid OHLCV.
Live-source integration tests must be opt-in and must never be required for CI.


## Retrieval freshness gate

`get_data_status(instrument_id, as_of, max_age)` reports the retrieval age
of the newest stored bar and returns `fresh`, `stale`, or
`future_timestamp`. It returns `None` when no bar exists. The caller must
choose a suitable `max_age` for the provider and data frequency.

This is deliberately a retrieval-freshness check, not a trading-calendar
check: a snapshot fetched recently may still contain the previous session's
last bar during a market holiday or source delay. Exchange calendar and
expected-session validation are a separate milestone. A future retrieval
timestamp is never marked fresh.

`get_quality_issues(limit)` exposes persisted quality warnings in newest-first
order so dashboards and downstream gates can inspect revisions. Downstream
analysis must explicitly block stale or future-dated data rather than treating
a stale record as current.


`require_fresh_data(instrument_id, as_of, max_age)` is the fail-closed
entry point for downstream analysis. It raises `MarketDataError` when no
bar exists, the retrieval timestamp is in the future, or the source snapshot
is older than the caller's explicit freshness threshold. Analysis services
must call this gate before consuming market bars; a missing threshold is not
silently defaulted.
