# Instant IPO Re-Buy — Personal Execution Specification

## Purpose

This feature is for the repository owner's personal use. It prepares a buy order for a previously listed IPO on a later trading session and, only after explicit advance approval by the owner, hands that order to an officially authorized broker adapter when the symbol is confirmed tradable in the permitted market window.

This is **not** an IPO allocation feature and does not automate the first-day IPO subscription. The target scenario is buying more shares of an IPO on a later day when demand/queue activity may be high.

## User-approved workflow

1. The user selects the symbol and trading session.
2. IPO-Hunter displays the exact side (BUY), quantity, limit price, estimated value, available buying power, validity window, and all applicable risk checks.
3. The user explicitly approves this exact immutable order before the market trigger.
4. The app shows the order as **ARMED — NOT SUBMITTED**. The user can disarm/cancel it before dispatch.
5. A trusted market-state source confirms that this specific symbol is tradable and the relevant order window is permitted.
6. The coordinator performs a final freshness/risk/clock/approval check and hands the order to an authorized broker adapter once.
7. The app reports broker acknowledgement separately from exchange acceptance/fill. It never describes a handoff as a completed trade.

The approval is bound to the exact symbol, side, quantity, limit price, trading date/session, and expiry. Any change to one of these fields invalidates the approval and requires the user to approve again.

## Trigger requirements

A wall-clock time alone is not sufficient to trigger an order. The trigger must be based on a trusted, symbol-specific market state from an approved source. The implementation must distinguish at least:

- scheduled session time;
- pre-open / order collection;
- symbol halted or not yet tradable;
- continuous trading / permitted order-entry state;
- market closed or session ended;
- unknown or stale state.

If the source is missing, stale, contradictory, unauthenticated, or does not establish that order entry is permitted, the system must not dispatch.

The system must not infer that a symbol is tradable merely because the exchange's general opening time has passed.

## Latency measurement

The requested engineering target is **under 300 ms**, but this is a target to measure, not a promise.

Record separate monotonic timestamps/durations for:

- market-state event received;
- trigger accepted by the coordinator;
- final validation completed;
- broker adapter handoff started/completed;
- broker acknowledgement received;
- exchange/order status confirmed, when available.

The current `FastIPOCoordinator` measures only the local interval around the dispatcher call (trigger-to-handoff). That metric does not prove that the broker received, accepted, or placed the order in the exchange queue within 300 ms. Report end-to-end stages separately and never combine them into one misleading latency number.

## Safety and duplicate protection

- Live dispatch remains disabled until a current, documented, officially authorized broker interface is confirmed.
- Do not use private/undocumented endpoints, browser automation, session-cookie extraction, or credential sharing.
- Never store the broker password or one-time authentication codes in IPO-Hunter.
- Recheck order approval, symbol, price limits/tick size, quantity, buying power, source freshness, session date, and allowed trading window immediately before handoff.
- Use a stable idempotency key if the broker API supports it.
- A timeout or ambiguous response becomes `UNKNOWN`; do not blindly retry. Reconcile broker order status first.
- A duplicate trigger must not cause a second order.
- If the user disarms the order before dispatch, it must not be sent.
- If the symbol is halted, the order window is disallowed, or any required input is uncertain, fail closed.
- Do not attempt to jump the queue, bypass exchange rules, or exploit privileged network placement.

## Required states

Suggested feature-level states:

`DRAFT -> VALIDATED -> USER_APPROVED -> ARMED -> TRIGGERED -> HANDOFF_STARTED -> BROKER_ACKNOWLEDGED`

Exceptional states:

`DISARMED`, `EXPIRED`, `BLOCKED`, `UNKNOWN`, `REJECTED`, `RECONCILIATION_REQUIRED`.

The existing order ledger already has `DRAFT`, `VALIDATED`, `APPROVED`, `SUBMITTING`, `ACCEPTED`, `REJECTED`, `UNKNOWN`, `RECONCILED`, and `CANCELLED`. Map feature states to the ledger without weakening its transition rules. Do not equate `ACCEPTED` with a fill.

## Implementation stages and release gates

1. **Specification and UI:** immutable pre-approved order summary, arm/disarm, expiry, visible status.
2. **Market-state adapter (read-only):** consume a documented/approved market-state source; add stale/unknown/halt handling.
3. **Deterministic simulator:** replay recorded market-state events; test duplicate, late, early, stale, contradictory, and missing events.
4. **Latency instrumentation:** benchmark trigger-to-handoff separately from broker and exchange acknowledgement.
5. **Broker authorization gate:** obtain and verify current official documentation and explicit permission for the specific API and automated submission use.
6. **Paper mode:** exercise the full state machine without live orders.
7. **Limited live pilot:** only after all gates pass, with conservative capital/quantity caps, explicit per-order advance approval, audit logs, and a kill switch.

No production live-order integration is implied by this document.

## Current repository facts

At the time this specification was added:

- `engine/ipo_fast_execution.py` has a one-shot coordinator and requires `broker_api_authorized=True`; it does not contain a broker integration.
- `engine/scheduler.py` is read-only and returns `READY_FOR_HUMAN_REVIEW`; it does not submit orders.
- `engine/order_store.py` persists order lifecycle/audit events and blocks unsafe state transitions.
- `server/api.py` is an authenticated draft-preparation API and reports broker connection disabled.
- The README states that a publicly supported Mofid/EasyTrader API has not been confirmed.

Therefore the feature is **not live-capable yet**. The next engineering work should begin with a read-only market-state contract and simulator, not a live adapter.
