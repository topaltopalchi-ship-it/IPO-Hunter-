# Instrument catalogue and history

The module stores instrument identity, ticker, market, industry/sector, status,
ISIN/source code, display name, and source-provided effective date.

## Guarantees

- Stable instrument_id is the primary identity; ticker is not a permanent ID.
- Market and status use explicit enums: active, suspended, inactive, unknown.
- Each insert or actual change appends a history event with changed fields,
  before/after values, observation time, and source reference.
- Identical replay is idempotent and does not create duplicate history.
- Duplicate IDs and source codes in one batch are rejected.
- A source-code collision with another instrument fails instead of silently
  reassigning identity.
- Search supports ticker text, market, and status filters.

## Limits

This is a storage and validation foundation, not a live or complete Tehran
Stock Exchange / Iran Fara Bourse symbol list. No source adapter is connected.
Production use still needs a reviewed, authorized source, reconciliation rules
for mergers and identifier changes, and market-session-aware status updates.
The valid_from field is source-provided effective-date metadata; it is not
inferred from retrieval time. History records observations, not proof of
official legal effective dates.

No orders are sent by this component.
