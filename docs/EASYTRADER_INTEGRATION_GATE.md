# EasyTrader Integration Gate

Review date: 2026-12-14

## Decision

**Live EasyTrader integration remains disabled.** Public code provides useful technical observations about the EasyTrader web application's current internal traffic, but it does not establish a supported public API contract or permission for third-party automated order submission.

This document records research findings and the safe engineering boundary for IPO-Hunter. It is not a broker API specification.

## Public technical observations

The public repository `Mahdi-mghs/AutoBuy-MofidBroker` reports a traffic-capture exercise dated 2026-10-16 and describes:

- Browser-based login through the EasyTrader web application and its identity provider.
- A JWT bearer token used by the web application for subsequent requests.
- Internal service paths for symbol lookup, quote retrieval, account buying power, server time, order listing, and order submission.
- A browser-backed transport in its implementation because the author reports that direct non-browser HTTP requests encounter a WAF challenge.
- A measured minimum spacing between order submissions in that author's environment.

These are third-party observations about undocumented application internals. They can change without notice and are not an official service-level commitment, rate-limit policy, or permission to automate trading.

Reference material:
- https://github.com/Mahdi-mghs/AutoBuy-MofidBroker
- https://github.com/Mahdi-mghs/AutoBuy-MofidBroker/blob/main/easy_api.py
- https://github.com/Mahdi-mghs/AutoBuy-MofidBroker/blob/main/docs/adr/004-hybrid-http-api-mode.md

## What IPO-Hunter must not do

Until Mofid supplies a supported interface and explicitly authorizes this use case, IPO-Hunter must not:

- Call undocumented/private order endpoints.
- Harvest, extract, replay, or persist browser session tokens or cookies.
- Automate browser login or bypass WAF, TLS fingerprint, CAPTCHA, or other access controls.
- Guess API hosts, OAuth routes, request schemas, or credential formats.
- Submit, repeat, or cancel real orders through an unapproved interface.
- Treat a successful HTTP response as proof of exchange acceptance or a fill.

No broker username, password, OTP, cookie, JWT, or API secret belongs in source control, application logs, test fixtures, or this repository.

## Safe implementation boundary

The current branch already contains:

- `engine/market_state.py`: a provider-neutral, read-only, fail-closed market-state gate.
- `engine/market_data_provider.py`: a provider-neutral market-data ingestion contract with explicit provider allowlisting.
- `engine/clock_sync.py`: conservative clock-offset estimation from externally supplied trusted samples.
- `engine/ipo_fast_execution.py`: one-shot handoff coordination, with authorization required and no broker client implementation.
- `engine/order_store.py`: durable order lifecycle and audit records.

The next safe engineering increment is a **fixture-only EasyTrader contract test layer**. It may parse sanitized, manually supplied example payloads and validate field types, timestamps, symbol identity, price units, and freshness. It must not open network connections, perform login, acquire session tokens, or submit orders. A fixture parser is not a live adapter and must be labelled as such in code and UI.

## Evidence required before any live adapter

All of the following are release blockers:

1. Current written confirmation from Mofid that API access and automated order submission for the user's personal account are permitted.
2. Official, current API documentation or a broker-provided integration contract.
3. Supported authentication and token-expiry/revocation rules.
4. Official rate limits and order-entry session rules.
5. Documented order acknowledgement, duplicate handling, and reconciliation semantics.
6. A broker-approved non-production test procedure.
7. Security review for credential storage, transport, logging, and account isolation.

If Mofid does not provide an approved API, keep IPO-Hunter in read-only monitoring, order preparation, paper trading, and user-directed manual submission.

## Latency definitions

Measure these separately:

- Market event publication-to-client receipt.
- Client trigger evaluation.
- Local adapter handoff duration.
- Broker acknowledgement round trip.
- Exchange/order status confirmation.

A local HTTP round-trip or dispatcher duration is not evidence that an order entered the exchange queue within 300 ms. No latency guarantee is made by this project.

## Current status

- Official public Mofid/EasyTrader order API: not verified.
- Third-party observations of internal EasyTrader endpoints: found; unofficial.
- Authorized live broker adapter: absent and disabled.
- Network calls to EasyTrader from IPO-Hunter: none added by this review.
- Real orders submitted: none.
