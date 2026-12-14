# IPO-Hunter

**Intelligent IPO Analysis and Order-Preparation System for the Iranian Stock Market**

IPO-Hunter is being designed as an Android client with a server-assisted analysis and scheduling architecture. Its purpose is to help users evaluate IPO opportunities, prepare validated order drafts, and monitor order status with strict risk controls.

## Core capabilities
- IPO discovery and structured market-data ingestion.
- Transparent, configurable IPO evaluation rules.
- Suggested order price and quantity, subject to user review and limits.
- Buying-power and capital-limit validation.
- Order-intent tracking and duplicate-submission protection.
- Scheduling based on trusted time and permitted market windows.
- Paper trading, audit history, and latency measurement.
- Android interface for configuration, approval, and monitoring.

## Architecture
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the architecture, safety invariants, proposed repository layout, and delivery stages.

Key implementation files:
- `engine/ipo.py` — IPO offer model, readiness assessment, and quantity/value calculations.
- `engine/ipo_data.py` — provenance-aware JSON import and freshness/verification gate.
- `engine/ipo_analysis.py` — integrated source, currency, capital, buying-power, quantity, and risk readiness analysis.
- `engine/order_intent.py` — validated order-intent model and in-memory duplicate-intent guard.
- `engine/order_preparation.py` — revalidates IPO analysis and risk limits before persisting a draft as `VALIDATED`.
- `engine/order_store.py` — SQLite-backed durable order-intent ledger, lifecycle transitions, and audit history.
- `server/api.py` — authenticated FastAPI endpoints for analysis-backed order drafts, order lookup, and audit history; no broker submission.
- `engine/clock_sync.py` — conservative offset estimation from externally supplied trusted time samples.
- `engine/scheduler.py` — read-only schedule gate; it never submits or retries orders.
- `simulator/paper_trading.py` — in-memory paper-trading simulator; not a broker connection.
- `docs/IPO_DATA_CONTRACT.md` and `docs/DATA_IMPORT.md` — data requirements and import format.
- `docs/IPO_ANALYSIS.md` — integrated analysis rules, result meanings, and limitations.
- `docs/PAPER_TRADING.md` — simulator behavior and limitations.
- `docs/ORDER_LEDGER.md` — durable order-state lifecycle and persistence safety model.
- `docs/ORDER_PREPARATION.md` — analysis-to-order-draft workflow and human-approval boundary.
- `docs/INSTANT_IPO_REBUY.md` — personal-use, advance-approved IPO re-buy workflow, trusted market trigger, latency definitions, safety gates, and implementation stages.
- `docs/SERVER_API.md` — local server setup, endpoints, authentication, and prototype deployment limits.
- `docs/ANDROID_API_AUTH_PLAN.md` — secure per-user Android/server authentication plan and release gates; not yet implemented.
- `docs/DOCKER_DEPLOYMENT.md` — non-root container packaging, loopback-only exposure, persistent SQLite volume, and deployment hardening checklist.
- `docs/CLOCK_AND_SCHEDULER.md` — clock offset estimation, freshness, uncertainty, and schedule decisions.
- `docs/REFERENCE_REPOSITORIES_REVIEW.md` — static review of three public Mofid automation repositories.
- `docs/EASYTRADER_INTEGRATION_GATE.md` — current EasyTrader research findings, authorization blockers, and safe fixture-only next step.
- `.github/workflows/python-tests.yml` — automated Python test workflow.
- `.github/workflows/android-build.yml` — Android debug APK build workflow.

## Planned components
- `android/` — Android application.
- `server/` — initial authenticated API prototype; production deployment and scheduling remain planned.
- `broker-adapters/` — authorized broker integrations only.
- `engine/` — IPO analysis and domain logic.
- `simulator/` — paper-trading engine.
- `docs/` — technical and operational documentation.
- `tests/` — automated tests.

## Broker integration
Mofid / EasyTrader is a research target. A public, officially supported API has **not** yet been confirmed for this project. Undocumented endpoints must not be treated as approved APIs. Any live integration requires current broker documentation and explicit authorization.

## Safety first
- Simulation is the default; live trading remains disabled.
- Enforce capital, price, and quantity limits.
- Fail closed when market state, clock, buying power, source data, or order status is uncertain.
- Never blindly retry an order after an ambiguous response; check its status first.
- Do not bypass authentication, rate limits, broker safeguards, exchange rules, or permitted trading windows.
- Protect credentials and verify TLS certificates.
- Imported data is not independently authenticated by the importer; a human verification and audit workflow is still required.

## Current project status
The repository contains the IPO calculation and analysis engine, risk-checked draft preparation, a SQLite-backed order ledger with audited lifecycle transitions, conservative clock-offset estimation, a read-only schedule gate, an in-memory paper-trading simulator, provenance-aware offer import, an authenticated FastAPI draft/read prototype, and automated tests.

The Android app provides a Persian UI, local order-draft calculator, on-device SQLite draft history, draft deletion with confirmation, CSV-text sharing, and an HTTPS-only server health-check screen. A one-time local approval flow now records `LOCAL_APPROVED` and `LOCAL_ARMED` with an on-device audit trail. This state is **local to the phone only** and is not synchronized to the server or broker. The Android app still does not send authenticated order-draft requests to the server.

The API is a local-development prototype, not a production server. The Android/server per-user authentication plan is not implemented. The health-check screen only reads the public `/health` endpoint; it does not authenticate or create orders. No approved broker connection, live market-data feed, live order submission, or production deployment is available. The simulator does not model queue position, partial fills, fees, taxes, or real execution latency. The Android debug build and Python tests are validated by GitHub Actions for the current pull request.

## Roadmap
1. Requirements and repository foundation.
2. IPO data model and data-source validation.
3. Analysis engine and risk rules.
4. Order drafts, validation, and durable local lifecycle ledger.
5. Clock-offset estimator and read-only schedule safety gate.
6. Paper-trading simulator and automated tests.
7. Android control and reporting interface.
8. Production server hardening, scheduling, monitoring, and audit trail.
9. Authorized broker integration and staged verification.
