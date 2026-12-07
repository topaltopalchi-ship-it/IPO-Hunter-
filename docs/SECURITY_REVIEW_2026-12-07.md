# Security Review — 2026-12-07

## Scope

Reviewed the current `server/api.py`, `tests/test_server_api.py`,
`.env.example`, `pyproject.toml`, and the Android authentication plan.
This is a source review only; it is not a penetration test or deployment audit.

## Findings

### S1 — One shared API key is not per-user authentication

The protected routes currently use one process-wide `IPO_HUNTER_API_KEY`
through the `X-API-Key` header. The server does not establish a user identity,
issue individual sessions, or attach an authenticated account ID to a request.
The order ledger is shared by the process and the API uses a fixed actor label.

**Impact:** anyone holding the shared key can access order intents across the
whole API instance. This design cannot safely support multiple customers.

**Required fix:** replace the shared key with per-user sessions or a vetted
identity provider; derive the account identity from a verified token; scope
every order read, history read, and write by that account; test cross-account
denial. Do not put the shared key in an Android APK.

### S2 — Deployment is not approved

The repository has Docker deployment files, but source presence does not prove
that an image was built, a host was provisioned, TLS was configured, backups
were tested, or monitoring and secret rotation were enabled.

**Required fix:** private staging only after the identity and ownership controls
are implemented. Keep the service off the public internet until release gates
pass.

### S3 — Broker integration is intentionally absent

The API reports `broker_connection: disabled` and only prepares drafts for
human review. No live order submission should be enabled without current,
official broker documentation, authorization, and a separately tested adapter.

## Existing safeguards observed

- The API refuses a missing or incorrect API key on protected endpoints.
- A configured key shorter than 32 characters disables protected operations.
- Monetary inputs are required as decimal strings.
- Draft creation rechecks source freshness, reviewer reference, currency, and
  risk limits.
- Repeating the same intent and payload is idempotent; reusing an intent ID
  with a changed payload returns HTTP 409.
- Health is public but reports the broker connection as disabled.

## Release gates

- [ ] Per-user identity and session lifecycle implemented.
- [ ] Every order and audit query scoped to the authenticated user.
- [ ] Cross-account isolation tests pass.
- [ ] Android stores only short-lived session credentials using Android
      Keystore-backed encrypted storage; no shared API key in the APK.
- [ ] Login, refresh, and draft endpoints have rate limits and safe audit logs.
- [ ] Private staging deployment, TLS, backups, revocation, and recovery tested.
- [ ] Broker integration remains disabled until separately authorized and
      validated against official broker interfaces.

**Status:** prototype only. This review does not certify the service as
production-ready and does not authorize live trading.
