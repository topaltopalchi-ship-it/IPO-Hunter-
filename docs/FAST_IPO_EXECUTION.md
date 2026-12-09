# Fast IPO execution design

## Target
Measure a local performance objective of less than 300 ms from detection of
the official IPO start event to completion of handing a previously validated
order to an authorized broker API adapter. Broker acknowledgement is a
separate metric and is not included in this target.

## Current implementation
`engine/ipo_fast_execution.py` provides a fail-closed coordinator and
monotonic latency measurement. It accepts a dispatcher interface but ships
with no broker network adapter and cannot submit a live order by itself.
A stable intent ID is passed as the adapter idempotency key. Ambiguous
dispatches are not retried automatically.

## Required before live use
- Confirm a documented, officially permitted API from Mofid and its order
  submission, authentication, rate-limit, and idempotency semantics.
- Obtain an authoritative IPO start event and define clock synchronization
  and event freshness rules.
- Pre-validate offer terms, permitted quantity, buying power, user limits,
  account state, and user approval before the event.
- Run paper tests and load/latency tests from the intended deployment region.
- Record trigger-to-handoff latency separately from broker acknowledgement.
- Fail closed on stale data, clock uncertainty, duplicate events, API errors,
  or uncertain order state. Never blindly retry an ambiguous submission.

The 300 ms target is an engineering objective, not a guarantee. Network,
broker, exchange, and event-source delays are outside the coordinator's
control. No live order path is enabled by this change.

## Mofid-specific integration decision

Mofid's official public Telegram channel has described a broker-native Orbis
feature for submitting an IPO purchase request outside market hours, with
Mofid sending the order automatically during the supervisor-announced window.
The EasyTrader channel also has an older notice saying automatic IPO order
submission was unavailable after a rule change. These notices are historical
and do not establish the feature's current availability for this account or
current IPO rules. Confirm the current Orbis UI and terms directly with Mofid
before relying on it.

Preferred integration order:
1. If the current Mofid Orbis app supports the broker-native IPO request for
   this offer, IPO-Hunter should prepare the verified offer, quantity and
   budget checks, then guide the user to review and submit that request in
   Mofid. Track the request status only through an authorized documented path.
2. Build a direct API adapter only if Mofid supplies written authorization
   and official API documentation covering IPO orders, authentication,
   idempotency, rate limits, and permitted automation.
3. Do not copy private browser/mobile endpoints, harvest session tokens, or
   automate undocumented APIs. Public code examples and reverse-engineered
   endpoints are not proof of permission or a stable API.

The 300 ms target remains relevant only to an officially authorized direct
API dispatch path. It is not a requirement for broker-native scheduling,
where Mofid controls the actual send time.
