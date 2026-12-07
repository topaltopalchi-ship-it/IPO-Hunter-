# Durable Order Ledger

## Purpose

The SQLite ledger persists order intents and their lifecycle history across process restarts. It is a local persistence prototype only: it does not connect to Mofid, submit/cancel orders, or retry requests.

## Lifecycle

DRAFT -> VALIDATED -> APPROVED -> SUBMITTING -> ACCEPTED / REJECTED / UNKNOWN

UNKNOWN -> RECONCILED

DRAFT, VALIDATED, and APPROVED may be cancelled. Terminal states cannot be reopened through this prototype.

## Safety behavior

- intent_id is a primary key; duplicate creation is rejected by SQLite.
- State transitions use BEGIN IMMEDIATE and compare the expected current state, preventing stale concurrent updates from silently overwriting a newer state.
- The state update and audit event are committed in the same transaction.
- Prices are stored as decimal strings, not binary floating-point values.
- UNKNOWN is deliberately not allowed to transition back to SUBMITTING. A timeout after a possible submit must be reconciled against broker-side order records before any separate decision.
- Audit details must not contain passwords, tokens, cookies, or other credentials.

## Important limitations

- This is a persistence/state-machine foundation, not a broker adapter or production deployment.
- The database file must be placed on protected storage with suitable filesystem permissions and backups.
- SQLite is appropriate for the initial single-node prototype; multi-host deployment would need a server database and explicit concurrency design.
- The ledger cannot guarantee broker-side exactly-once execution. It can prevent duplicate local intents and preserve uncertainty for reconciliation.
- No live order has been sent by this module.

## Tests

Run:

    python -m pip install -e ".[dev]"
    python -m pytest -q
