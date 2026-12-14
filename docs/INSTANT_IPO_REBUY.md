# Instant IPO Re-Buy — Offline-Only Specification

## Purpose

This document describes a local preparation and reminder workflow for a later-day IPO buy scenario. IPO-Hunter runs on one Android phone and has no API, backend, server, cloud database, or network connection.

The app can calculate, validate, approve, arm, remind, and audit a draft locally. It cannot submit a real order to Mofid/EasyTrader or any other broker.

## Local workflow

1. The user enters or imports an IPO symbol and the relevant trading-session details.
2. The app displays BUY side, quantity, limit price, estimated value, user-entered buying power, validity window, and risk checks.
3. The user confirms this exact draft on the phone.
4. The app records `LOCAL_APPROVED` and then `LOCAL_ARMED` in the on-device SQLite audit ledger.
5. The app may show a local reminder at the user-configured time.
6. The app never sends an order or represents local readiness as broker acknowledgement or exchange acceptance.

Approval is tied to the stored draft. Editing a draft requires a new approval. The user can delete/disarm a local draft before any reminder.

## Market data and trigger limitations

- No live market-data feed is connected.
- User-entered or imported data is not automatically authenticated or guaranteed current.
- A local clock reminder is not proof that the symbol is tradable or that order entry is permitted.
- If the user has not verified the current market state independently, the app must not label a local reminder as a confirmed trading trigger.

## Latency

The requested 300 ms target cannot be measured or guaranteed by an offline-only app that has no live market feed and no authorized broker connection. Local UI response time is not broker execution latency, exchange queue placement, acknowledgement, or fill time.

## Safety and duplicate protection

- No private or undocumented broker endpoints.
- No browser login automation, session-cookie extraction, credential capture, or WAF bypass.
- No broker passwords, OTPs, cookies, JWTs, or API keys in the app.
- A local `LOCAL_ARMED` status is never `SUBMITTED`, `ACCEPTED`, or `FILLED`.
- Duplicate local intent IDs and duplicate local approval are rejected.
- Data uncertainty must remain visible; the app must not invent a live market status.
- No automatic order retry exists because no order submission exists.

## Local states

`LOCAL_DRAFT -> LOCAL_APPROVED -> LOCAL_ARMED`

A future local cancellation state may be added. None of these states represent broker-side order status.

## Implementation stages

1. Offline Android workflow, approval, local audit, and disarm/delete.
2. User-controlled import of official announcements with source/time metadata.
3. Local reminders and freshness warnings.
4. Deterministic paper-trading scenarios and offline replay.
5. Local export/backup and restore.

Live broker integration is outside the current product scope. It must not be added through private endpoints or undocumented automation.
