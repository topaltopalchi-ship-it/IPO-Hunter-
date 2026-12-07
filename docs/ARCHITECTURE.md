# IPO-Hunter Architecture (Draft)

## Purpose
IPO-Hunter is an Android and server-assisted system for researching Iranian IPOs, evaluating configurable scenarios, preparing orders, and monitoring order status. It must not place live orders until an authorized and documented broker integration is available.

## Initial product boundary
- Android app: configuration, review, approval, status, and audit history.
- Analysis engine: IPO data normalization, configurable evaluation rules, and transparent recommendations.
- Order manager: validated order drafts, buying-power checks, quantity/price limits, and duplicate prevention.
- Scheduler: trusted time synchronization and execution only within the broker/exchange-permitted window.
- Simulation: paper trading, deterministic test fixtures, and latency measurements without live submission.

## Safety invariants
1. Default to simulation; live trading is disabled by default.
2. Fail closed if market status, buying power, clock synchronization, or broker response is uncertain.
3. Enforce user-configured maximum capital, quantity, and price limits before any order can be submitted.
4. Assign a durable client-side order intent ID and prevent duplicate submissions.
5. If a submission response is ambiguous, query order status before considering any further action. Never blindly retry.
6. Use TLS certificate verification and secure credential storage; never write credentials or tokens to logs.
7. Do not bypass authentication, rate limits, broker safeguards, exchange rules, or permitted trading windows.
8. Treat undocumented/private endpoints as unapproved until the broker explicitly authorizes their use.

## Broker integration status
Mofid / EasyTrader is a research target only. No public, officially supported API has been confirmed for this project. The integration must remain behind an adapter interface and disabled until written authorization and current technical documentation are obtained.

## Proposed repository layout
- android/ — Android client
- engine/ — IPO evaluation and market-data domain logic
- server/ — scheduling and service layer
- broker-adapters/ — documented, authorized broker connectors only
- simulator/ — paper-trading and deterministic simulation
- docs/ — architecture, decisions, operational procedures
- tests/ — unit, integration, and safety tests

## Delivery stages
1. Repository foundation and documented requirements.
2. IPO calendar/data ingestion with source and freshness tracking.
3. Transparent analysis rules and configurable risk limits.
4. Order-draft validation and duplicate-protection logic.
5. Paper-trading simulator and automated tests.
6. Android control and reporting interface.
7. Server scheduling, monitoring, and audit trail.
8. Broker adapter only after authorization; staged testing before any live use.

## Current status
The repository contains a working Android debug application (version 0.1.0, versionCode 1) with a Persian interface, local purchase calculator, on-device SQLite draft history, draft deletion, and CSV-text sharing. The Settings screen now includes an HTTPS-only `/health` connectivity check; it sends no broker credentials and does not create orders. The Android client is not yet integrated with the authenticated draft API. The FastAPI service remains a local-development prototype, not a deployed production server. No approved broker connection, live market-data feed, or live order submission is available.
