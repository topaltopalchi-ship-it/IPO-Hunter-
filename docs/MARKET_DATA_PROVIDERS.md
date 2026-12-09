# Market data provider boundary

The provider boundary is intentionally transport-neutral. It does not scrape
websites, call undocumented endpoints, store credentials, or assume that a
publicly reachable endpoint is authorized for automated use.

## Contract

A reviewed adapter implements `MarketDataProvider` and returns one
`MarketDataSnapshot` for a bounded date range. Each snapshot carries source
provenance, an instrument catalogue, canonical daily bars, and the original
payload for audit/replay.

## Safety gates

- Provider names must be explicitly present in
  `MarketDataIngestionService(allowed_provider_names=...)`.
- Snapshot source identity must match the adapter identity.
- Instrument IDs and market codes must not be duplicated in one snapshot.
- Bars must carry the same provenance, must not duplicate an instrument/day,
  and must fall within the requested date range.
- The canonical store still validates OHLCV, price units, instrument identity,
  and persists the raw snapshot hash.
- This allowlist is an application control, not proof of legal authorization.
  Before enabling a real provider, document its official interface, terms,
  permission, rate limits, update cadence, and data-field definitions.

## Transaction boundary and known limitation

Instrument catalogue upsert and bar ingestion currently use separate SQLite
transactions. A failure during bar ingestion can leave newly upserted
instruments without bars. It cannot create a partial bar batch because the
bar write itself is transactional. A future migration should combine both
operations in one transaction if strict all-or-nothing catalogue+bar imports
are required.

## No live adapter yet

Tests use an in-memory fixture provider only. No live market source is
configured or called by this module.
