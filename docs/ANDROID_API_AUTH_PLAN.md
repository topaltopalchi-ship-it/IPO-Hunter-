# Android-to-Server Authentication Plan

## Current boundary

The Android app currently stores only the HTTPS base URL and calls the public
`GET /health` endpoint. It does not send authenticated order-draft requests.
The FastAPI `X-API-Key` mechanism is a local-development prototype and must
not be embedded in an APK: APK contents can be extracted.

No broker credentials, broker session cookies, or private EasyTrader endpoints
belong in the Android app or this API prototype.

## Required production design

1. **User identity** — introduce a supported identity provider or a server-owned
   account system with verified enrollment, password reset/recovery, and
   account disablement. Do not invent a shared app-wide secret.
2. **Short-lived access tokens** — issue per-user, audience-restricted tokens
   with expiry and rotation. The server validates issuer, audience, signature,
   expiry, and account status on every protected request.
3. **Refresh-token handling** — store refresh credentials only in Android
   Keystore-backed encrypted storage; rotate on use, revoke on logout, and
   revoke all sessions after account recovery or suspected compromise.
4. **Transport** — require HTTPS with normal certificate and hostname
   verification. Never disable TLS checks. Apply request timeouts and bounded
   response sizes. Consider certificate pinning only with a documented
   rotation/recovery strategy.
5. **Authorization** — scope every draft and audit query to the authenticated
   user. A valid token for one account must never read another account's data.
6. **Abuse controls** — rate-limit login, token refresh, and draft endpoints;
   monitor repeated failures; avoid logging authorization headers, tokens,
   passwords, or sensitive account data.
7. **Idempotency** — keep the durable `intent_id` and canonical request
   fingerprint. Exact retries return the existing draft; a changed payload
   with the same ID returns HTTP 409. Ambiguous results must be resolved by
   reading the existing intent, never by blindly creating a new one.
8. **Operational controls** — use managed secrets, database backups, audit
   retention, security updates, alerting, and a tested incident-revocation
   procedure before public deployment.

## Safe implementation sequence

- Keep the existing public health check read-only.
- Add account/session endpoints and tests on the server before connecting the
  Android UI to protected endpoints.
- Add per-user ownership to the ledger and test cross-account access denial.
- Add Android login/session renewal using Keystore-backed storage.
- Only then add authenticated draft creation and read-back.
- Deploy to a private staging host, run security and failure-mode tests, and
  review logs for secret leakage.
- Keep broker submission absent. Any future broker adapter requires current
  official documentation and explicit broker authorization.

## Release gate

This plan is not an implemented authentication system. Until every required
step above is implemented and independently tested, the API must remain a
local/private prototype and must not be exposed as a public service. The
Android app must not contain a server API key or broker credential.
