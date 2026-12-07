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

Planned components:
- `android/` — Android application.
- `engine/` — IPO analysis and domain logic.
- `server/` — scheduling and service layer.
- `broker-adapters/` — authorized broker integrations only.
- `simulator/` — paper-trading engine.
- `docs/` — technical and operational documentation.
- `tests/` — automated tests.

## Broker integration
Mofid / EasyTrader is a research target. A public, officially supported API has **not** yet been confirmed for this project. Undocumented endpoints must not be treated as approved APIs. Any live integration requires current broker documentation and explicit authorization.

## Safety first
- Simulation is the default; live trading remains disabled.
- Enforce capital, price, and quantity limits.
- Fail closed when market state, clock, buying power, or order status is uncertain.
- Never blindly retry an order after an ambiguous response; check its status first.
- Do not bypass authentication, rate limits, broker safeguards, exchange rules, or permitted trading windows.
- Protect credentials and verify TLS certificates.

## Current project status
This repository currently contains planning and architecture documentation. No production server, approved broker connection, live order submission, or installable Android APK is available yet.

## Roadmap
1. Requirements and repository foundation.
2. IPO data model and data-source validation.
3. Analysis engine and risk rules.
4. Order drafts and validation.
5. Paper-trading simulator and automated tests.
6. Android control and reporting interface.
7. Server scheduling, monitoring, and audit trail.
8. Authorized broker integration and staged verification.
