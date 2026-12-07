# Reference Repository Review

Review date: 2026-12-07

## Scope and evidence

This is a static review of public repository documentation and selected source files. No reference repository was executed, no broker account was used, and no live order was submitted. Findings describe inspected code; they do not prove current broker behavior, legal permission, or successful live execution.

Repositories inspected:
1. https://github.com/Mahdi-mghs/AutoBuy-MofidBroker
2. https://github.com/vahidbk/AutoRobotOnlinePlusMofidTrader
3. https://github.com/sajadghandehari/mofid-autotrader

## Executive conclusion

The repositories demonstrate browser-driven login, preconfigured order data, scheduling, and desktop UI automation, but none establishes a supported public Mofid order API. The first repository explicitly describes its endpoints as undocumented/unofficial. IPO-Hunter must keep broker execution disabled until Mofid provides written confirmation and a supported integration contract, or the user chooses a permitted manual-confirmation workflow.

## Repository findings

### 1. AutoBuy-MofidBroker

Observed design:
- Python + Playwright browser session for login.
- README describes using a JWT and calling EasyTrader service endpoints directly.
- README documents order submission, order-list verification, server-time lookup, balance lookup, retry cadence, and UI fallback.
- ADR-004 says the API endpoints are undocumented and unofficial, and records a capture procedure in which the order-submit request was aborted before reaching the broker.
- ADR-004 says an ambiguous 2xx response must stop rather than trigger a second submission, to reduce duplicate-order risk.

Risks and limitations:
- Captured private endpoints are not a public API contract and may change or be blocked.
- A browser-derived session token is a credential and must not be copied into logs, source control, or an insecure cache.
- Automatic UI fallback after an ambiguous submit can create a duplicate unless the first order is conclusively reconciled.
- Timing and minimum-interval statements are repository observations, not official market rules or guaranteed service levels.
- The repository's own tests do not prove broker authorization or live-order correctness.

Safe lessons:
- Separate authentication, read-only data, order preparation, submission, and reconciliation.
- Read back symbol, quantity, and price before any user-approved action.
- Treat uncertain submission outcomes as UNKNOWN and reconcile against the broker's order list; never blindly resubmit.
- Keep TLS certificate verification enabled.
- Preserve a manual stop/inspection path.

Rejected:
- Blind repeated POSTs or repeated UI clicks to chase queue position.
- Reusing undocumented endpoints as if they were a supported API.
- WAF/TLS-fingerprint workarounds or bypasses.
- Automatic UI fallback after an ambiguous order result.

### 2. AutoRobotOnlinePlusMofidTrader

Observed design:
- Python scripts, Chrome/browser session handling, cookie-based session reuse, JSON/TinyDB order list, and a custom RealTimer.
- Order records include target time, quantity, price, ISIN, repeat count, and repeat interval.
- The inspected source schedules the original order and additional repeated orders.

Risks and limitations:
- The timer uses the machine's local wall clock rather than a broker-confirmed server clock.
- The timer worker uses very short sleep intervals near the target and a class-level list, creating maintainability and concurrency concerns.
- Repeated orders are separate order attempts; repetition is not equivalent to safe retry or idempotency.
- Cookie/session files are sensitive credentials and require protected storage and expiry handling.
- The inspected code does not establish a durable order-state ledger or reliable broker-side idempotency key.

Safe lessons:
- Keep order parameters in a validated, reviewable data structure.
- Make schedule targets explicit and record the time source and timezone.
- Keep scheduling independent from order-state transitions.

Rejected:
- Repeated submissions as a default strategy.
- Naive local-clock scheduling for a time-critical financial action.
- Treating a cookie file as a complete authentication/security design.

### 3. mofid-autotrader

Observed design:
- Python desktop application using PyQt5 and Selenium.
- Login fields are collected in a desktop form.
- The inspected source uses fixed XPath selectors, waits, and repeated buy-button clicks.
- The README says the application has no database and that network latency/ping affect results.

Risks and limitations:
- Fixed XPath selectors are brittle when the broker UI changes.
- The source shows a loop that clicks the buy flow repeatedly; this can create multiple orders.
- The inspected source has no durable order reconciliation or idempotency mechanism.
- A bundled executable and ChromeDriver increase distribution and maintenance burden.
- UI automation is vulnerable to modal changes, loading delays, and ambiguous confirmation states.

Safe lessons:
- A desktop UI can be useful for human configuration and visibility.
- Show a clear pre-action review of symbol, price, quantity, and estimated cash requirement.
- Provide explicit status and stop controls.

Rejected:
- Repeated buy-button clicks.
- Hard-coded UI paths as a production integration contract.
- Assuming that a desktop executable is inherently safer or faster.

## Cross-repository comparison

| Concern | Observed patterns | IPO-Hunter decision |
|---|---|---|
| Integration | Browser automation and undocumented internal endpoints | No live adapter until an authorized interface is confirmed |
| Authentication | Browser login, JWT/cookie reuse, desktop login form | Never store credentials/tokens in repository; use a reviewed secure design |
| Timing | Local clock, broker clock, busy waits, repeated attempts | Server-time offset measurement; explicit timezone; no early or burst submissions |
| Duplicate protection | Order-list checks in one project; weak/no durable guarantees in others | Durable idempotency key + state ledger + reconciliation |
| TLS/WAF | One codebase describes browser-context transport; older code disables certificate checks | TLS verification always on; no bypasses or fingerprint evasion |
| Testing | Mock/unit tests and browser smoke tests | Unit, integration-mock, failure-injection, and paper-trading tests; no live orders in CI |
| User control | Manual and automated modes | Human review and explicit authorization remain mandatory |

## IPO-Hunter implementation requirements

1. Keep the current engine data-validation and paper-trading layers separate from any broker adapter.
2. Introduce a durable order state machine before implementing a broker connector:
   - DRAFT
   - VALIDATED
   - APPROVED
   - SUBMITTING
   - ACCEPTED
   - REJECTED
   - UNKNOWN
   - RECONCILED
   - CANCELLED
3. Assign a unique client intent ID before approval and persist it transactionally.
4. On timeout or connection loss after a submit attempt, transition to UNKNOWN. Query order status before considering any further action. Do not retry a potentially accepted order.
5. Record an immutable audit event for each state transition, including timestamp, actor, data-source references, and decision reason. Never log passwords, tokens, or session cookies.
6. Keep paper trading clearly labeled as simulation; do not model a simulated fill as proof of queue priority or actual execution.
7. Do not implement undocumented broker endpoints, browser-token harvesting, WAF workarounds, or high-frequency retry loops as production behavior.

## Mofid API status

As of this review, no official public Mofid order API specification or developer portal has been verified. Public repository examples and captured web-app endpoints are not sufficient evidence. Official EasyTrader communications describe product features, including offline IPO order functionality, but that does not establish a general-purpose public order API.

Required before live integration:
- Written confirmation from Mofid that the intended automation and API access are permitted.
- Official API documentation and supported authentication flow.
- Rate limits, market-session rules, order idempotency/reconciliation semantics, and support contact.
- A non-production test environment or a broker-approved test procedure.

## Next engineering step

Implement a SQLite-backed order-intent ledger and deterministic state machine, with tests for duplicate intent IDs, process restart, concurrent approval, timeout-after-submit, and reconciliation. This can be developed and tested without contacting Mofid or sending a real order.