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
