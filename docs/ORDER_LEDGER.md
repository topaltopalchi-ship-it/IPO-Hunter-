# Local Order Ledger

## Purpose

The order ledger stores order drafts and their lifecycle history locally. It is an offline persistence component; it is not an API, server, broker adapter, or exchange connection.

## Core lifecycle model

```text
DRAFT -> VALIDATED -> APPROVED -> ARMED
```

- `ARMED` means the draft has been validated and explicitly approved. It is still local and **not submitted**.
- Broker states such as `SUBMITTING`, `ACCEPTED`, `REJECTED`, `UNKNOWN`, and `RECONCILED` are not used by the Android offline workflow and must never be inferred from local events.
- Drafts can be cancelled/deleted locally according to the ledger rules.

## Android local lifecycle

The Android app stores `LOCAL_DRAFT`, then after a confirmation dialog records `LOCAL_APPROVED` followed by `LOCAL_ARMED` in its on-device SQLite audit table. The status and audit history remain on this phone. No synchronization or network call occurs.

## Safety behavior

- `intent_id` is a primary key; duplicate local draft creation is rejected.
- State transitions compare the expected current state to prevent stale updates.
- State update and audit event are committed in the same SQLite transaction.
- Prices are stored as decimal strings, not binary floating-point values.
- Local audit records must not contain passwords, tokens, cookies, OTPs, or other credentials.
- `LOCAL_ARMED` cannot be interpreted as a broker-ready or broker-accepted order.

## Limitations

- This is local persistence, not broker-side exactly-once execution.
- Data remains on the device and may be lost if app data is cleared or the app is uninstalled.
- Use the user-controlled CSV export as a basic backup; a dedicated encrypted backup/restore feature is a future task.
- No live market data, API, backend, cloud synchronization, or live order submission exists.

## Tests

Run:

    python -m pip install -e ".[dev]"
    python -m pytest -q
