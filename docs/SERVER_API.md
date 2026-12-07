# Server API Foundation

The first server milestone is an authenticated HTTP API around the existing
IPO analysis and SQLite order ledger. It provides:

- `GET /health`: service health and explicit broker-disabled status.
- `POST /v1/orders/drafts`: parse a supplied IPO offer, run freshness/source,
  currency, capital and buying-power gates, recheck risk limits, and persist
  only a `VALIDATED` draft. Identical retries using the same `intent_id` and
  exact request body return the existing order; a changed body with that ID
  returns HTTP 409 instead of creating or replacing an order.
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

## Draft request shape

The Android client sends a JSON body to `POST /v1/orders/drafts`. Monetary
values are decimal strings, never binary floating-point numbers:

```json
{
  "intent_id": "client-generated-unique-id",
  "offer": {
    "symbol": "IPO1",
    "offer_price": "12500",
    "max_quantity_per_person": 300,
    "minimum_quantity": 1,
    "currency_unit": "IRR",
    "source": {
      "source_name": "Official announcement",
      "source_reference": "official-notice-reference",
      "published_at": "2026-12-07T08:00:00Z",
      "retrieved_at": "2026-12-07T08:30:00Z",
      "source_kind": "official",
      "verification_status": "verified",
      "reviewer_reference": "internal-review-record"
    }
  },
  "available_capital": "1000000",
  "user_capital_limit": "500000",
  "buying_power": "400000",
  "capital_currency_unit": "IRR",
  "max_source_age_seconds": 7200,
  "risk_limits": {
    "max_capital": "400000",
    "max_quantity": 100,
    "min_price": "10000",
    "max_price": "15000"
  }
}
```

The sample values are illustrative only, not a real IPO offer or a
recommendation. The server requires a reviewer reference, but this field alone
does not authenticate the reviewer or independently verify the announcement.
That trusted review process must be implemented before production use.

A successful response contains the analysis and a persisted order with status
`VALIDATED`. A blocked analysis returns HTTP 422 with machine-readable reason
codes. The server stores a SHA-256 fingerprint of the canonical request body
in the audit event. An exact replay with the same `intent_id` returns the
existing order without adding another ledger event. Reusing the ID with a
different body, or an older record without a stored fingerprint, returns HTTP
409; clients should read the existing order and resolve the conflict rather
than silently generate a new ID after an ambiguous response.
