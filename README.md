# IPO-Hunter

**Offline-first Android IPO analysis and local order-preparation app**

IPO-Hunter is designed to run directly on an Android phone. The product has no application API, no backend server, no cloud database, and no server dependency. Calculations, draft storage, approval history, and local notifications are handled on the device.

## Product principles
- Android-first and offline-first.
- No application API, web service, backend, or server.
- No Netlify, Supabase, Firebase, or cloud account is required.
- No broker password, OTP, session cookie, JWT, or API key is stored by the app.
- No private or undocumented broker endpoints, browser-session extraction, or WAF bypass.
- No live order submission is implemented. A local `ARMED` state means approved and prepared on this phone only; it is not a broker order.

## Current Android capabilities
- Persian Android interface with a dedicated offline multi-stock technical-analysis screen.
- Persistent offline portfolio tracker: user-entered holdings, average cost, last entered price, market value, profit/loss, and aggregate return; positions are stored locally on the device.
- Import daily OHLCV history for multiple symbols from a user-selected CSV file; imported data is stored in the app's private local files.
- Rule-based technical indicators: SMA20, SMA50, RSI14, MACD histogram, and current-volume / 20-day-average-volume ratio.
- Explainable classifications: buy-watch, hold/wait, sell-review, or insufficient/stale data; these are technical flags for human review, not guaranteed predictions or personalized investment advice.
- Local order quantity and budget calculator.
- Private on-device SQLite storage for drafts.
- One-time user confirmation and local `LOCAL_APPROVED` → `LOCAL_ARMED` audit trail.
- Draft history, deletion confirmation, and CSV text sharing/export.
- Unified versioned offline JSON backup and restore for order drafts, the complete audit trail, and portfolio positions; restore requires both local databases to be empty and rolls back both stores if the cross-database restore fails.
- Offline settings page showing local draft counts and the no-server policy.
- No Android `INTERNET` permission and no network calls.

## Core modules
- `engine/ipo.py` — IPO offer model, readiness assessment, and quantity/value calculations.
- `engine/ipo_data.py` — provenance-aware data model and freshness/verification gate.
- `engine/ipo_analysis.py` — source, currency, capital, buying-power, quantity, and risk readiness analysis.
- `engine/order_intent.py` — validated order-intent model and duplicate-intent guard.
- `engine/order_preparation.py` — analysis and risk-limit validation for order drafts.
- `engine/order_store.py` — SQLite-backed lifecycle ledger and audit history for local/core use.
- `engine/clock_sync.py` — conservative offset estimation from supplied trusted-time samples.
- `engine/scheduler.py` — read-only schedule safety gate; no order submission.
- `simulator/paper_trading.py` — paper-trading simulator; not a broker connection.
- `android/` — standalone Android application.
- `docs/EASYTRADER_INTEGRATION_GATE.md` — why undocumented EasyTrader endpoints are not used.
- `docs/ORDER_LEDGER.md` — order-state lifecycle and local persistence safety.
- `docs/INSTANT_IPO_REBUY.md` — intended workflow, trigger definitions, and latency limitations.

## Broker and market-data boundary
Mofid / EasyTrader is not connected. No official authorized order interface has been established for this app. No private endpoint, login automation, session token, or undocumented protocol will be used. Market information must be entered/imported by the user from a source they independently verify. The app does not claim that manually entered data is live or authenticated.

A local `ARMED` record is only an on-device reminder/state. Without a documented, authorized broker route, the app cannot submit a real order. It must not imply otherwise.

## Build and tests
Run Python tests:

    python -m pip install -e ".[dev]"
    python -m pytest -q

Build the Android debug APK through the GitHub Actions workflow `.github/workflows/android-build.yml`.

## Current limitations
- No live market-data feed: the user must import current daily OHLCV CSV data. Without that file the app cannot scan the whole market.
- No intraday quotes, order-book depth, queue detection, or live broker data.
- The technical analyzer is rule-based and does not perform fundamental valuation or predict returns.
- Portfolio valuation uses manually entered quantities and prices; it does not fetch live quotes, calculate fees/tax automatically, or issue buy/sell recommendations.
- No API or backend.
- No cloud synchronization; user-controlled JSON backup files can be moved between devices manually.
- No broker login or live order submission.
- No guaranteed 300 ms reaction or exchange acceptance time.
- Android local data can be lost if the app's data is cleared or the app is uninstalled; create and store JSON backups outside the app. CSV is only a spreadsheet export and does not preserve the audit trail or portfolio; use the unified JSON backup for complete local recovery.
- The debug APK is for testing and is not a signed production release.

## Roadmap
1. Add import of user-supplied official market announcements and IPO terms, retaining source and timestamp metadata.
2. Extend the portfolio with allocation concentration warnings, position limits, and manually entered transaction history.
3. Extend technical analysis with more indicators, configurable rule sets, and historical backtesting.
4. Add local reminders and freshness checks without network access.
5. Validate backup/restore and CSV import on physical Android devices.
6. Keep live broker submission out of scope; the current product remains offline-only.
