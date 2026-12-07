# Server API Foundation

The first server milestone is an authenticated HTTP API around the existing
IPO analysis and SQLite order ledger. It provides:

- `GET /health`: service health and explicit broker-disabled status.
- `POST /v1/orders/drafts`: parse a supplied IPO offer, run freshness/source,
  currency, capital and buying-power gates, recheck risk limits, and persist
  only a `VALIDATED` draft.
- `GET /v1/orders/{intent_id}`: read a persisted draft.
- `GET /v1/orders/{intent_id}/history`: read its audit trail.

## Local run

Install the project and server dependencies:

```bash
python -m pip install -e ".[server,dev]"
```

Set a private API key of at least 32 characters and run on loopback:

```bash
export IPO_HUNTER_API_KEY='replace-with-a-private-32-character-or-longer-secret'
export IPO_HUNTER_DATABASE_PATH='./data/ipo_hunter.sqlite3'
uvicorn server.api:app --host 127.0.0.1 --port 8000
```

The Android client must send the key in the `X-API-Key` header. Never put a
production secret in source control or an APK. This first milestone is for
local development and controlled testing; before remote deployment, replace
the shared-key prototype with per-user authentication, TLS termination,
secret rotation, rate limiting, and operational monitoring.

## Safety and limitations

The server has no broker adapter and cannot submit, cancel, or retry a live
order. It does not independently fetch or authenticate IPO announcements.
Source verification and buying-power values are supplied by the trusted caller
and require a separately defined trusted ingestion/account integration. A
successful draft response means `VALIDATED`, not approved or submitted.

Bind to `127.0.0.1` for local tests. Do not expose this prototype directly to
the public internet. The health endpoint intentionally reveals no secrets.
