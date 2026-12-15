# IPO-Hunter Architecture — Offline-Only

## Non-negotiable product boundary

IPO-Hunter is a standalone Android application. It has **no application API, backend, server, cloud database, or network dependency**. It must remain usable in airplane mode after installation.

The Android application is the product runtime. Domain calculations and order-intent logic run locally; the on-device SQLite database stores drafts and audit events. No server process is required.

## Components
- Android UI: Persian screens for IPO data entry/import, calculation, review, approval, local state, and audit history.
- Local domain engine: offer normalization, source metadata, freshness checks, configurable risk limits, quantity calculations.
- Local order ledger: SQLite persistence with unique intent IDs and atomic audit transitions.
- Local scheduler: reminders and conservative time-window checks only; it does not dispatch orders.
- Paper-trading simulator: deterministic local scenarios; no broker connection.
- File import/export: user-controlled local files and CSV backup/share.

## Data flow

```text
User imports/enters announcement and account figures
                  |
                  v
       Local validation and analysis
                  |
                  v
        Local order draft (DRAFT)
                  |
          User confirmation
                  |
                  v
     LOCAL_APPROVED -> LOCAL_ARMED
                  |
                  v
        On-device audit/history
```

`LOCAL_ARMED` means the user approved a locally stored draft. It is not sent to any server or broker and is not an exchange order.

## Network policy
- The Android manifest must not request `android.permission.INTERNET`.
- Android source must not contain HTTP clients, URLs, remote health checks, login automation, or broker session handling.
- No FastAPI, REST, GraphQL, WebSocket, cloud sync, remote database, or server deployment is part of the product.
- GitHub Actions may build and test source code; it is a development tool, not a runtime dependency of the installed app.
- Sharing/export is initiated by the user through Android's system share sheet and does not create an app-owned network connection.

## Broker integration and safety
Mofid / EasyTrader is not connected. Do not reverse engineer or call private undocumented endpoints, harvest browser tokens/cookies, automate credential entry, or bypass WAF/authentication controls.

Without an official, authorized broker route, the app cannot submit a real order. No local flag, approval, schedule event, or `ARMED` status may be treated as permission to send an order. The current product scope is offline analysis, preparation, local reminders, audit, and simulation.

## Safety invariants
1. Local data is clearly marked as manually entered/imported and never represented as live broker data.
2. Reject invalid prices, quantities, and inconsistent capital limits.
3. Use decimal-safe calculations for money.
4. Persist approval and audit events atomically.
5. Prevent duplicate local intent IDs and duplicate local approval.
6. Do not convert `LOCAL_ARMED` to `SUBMITTED`, `ACCEPTED`, or `CONFIRMED`.
7. Do not promise 300 ms execution or broker acceptance.
8. Keep credentials, OTPs, cookies, JWTs, and broker secrets out of the app.

## Current status
The Android app has a Persian interface, local calculator, on-device SQLite draft history, one-time local approval and `LOCAL_ARMED` state, CSV sharing, and an offline settings screen. The app no longer has a server URL field or network health check and must not request Android internet permission. No broker connection, live market-data feed, API, backend, or real order submission exists.
