# Clock Synchronization and Schedule Gate

## Scope

This component is deliberately read-only. It estimates clock offset from externally supplied timestamp samples and evaluates a prepared intent against a configured schedule window. It does not open a socket, contact a broker, submit an order, retry, or perform a catch-up action.

## Clock estimate

For each sample:
- sent_at: local UTC timestamp immediately before the request.
- server_at: timestamp returned by a trusted and permitted time source.
- received_at: local UTC timestamp immediately after the response.

The estimator computes the midpoint of the local round trip, estimates offset as server timestamp minus midpoint, and uses half the round-trip duration as a conservative uncertainty bound. Among fresh samples it selects the lowest-latency sample. This is a basic offset estimate, not a full NTP implementation and not proof that the upstream timestamp is trustworthy.

Samples must be timezone-aware and chronological. Stale samples are rejected. The caller must enforce source authentication, TLS validation, and any provider-specific permission requirements.

## Schedule decisions

- CLOCK_UNAVAILABLE: no fresh sample, stale sample, or uncertainty above the configured limit.
- WAITING: target is in the future.
- READY_FOR_HUMAN_REVIEW: target is due and the corrected time is inside the allowed window.
- MISSED: target is past the late tolerance; no automatic catch-up is attempted.
- OUTSIDE_ALLOWED_WINDOW: corrected time is outside the explicitly configured window.

READY_FOR_HUMAN_REVIEW is not an order authorization and does not trigger a broker request. A separate approval and an independently authorized broker adapter would be required.

## Important limitations

- The estimator is not a certified NTP client and does not model asymmetric network paths, oscillator drift, leap seconds, or server timestamp semantics.
- Do not use a browser's undocumented internal endpoint as a trusted clock source without written broker permission and a documented contract.
- Production use needs a trusted time provider, monitored offset/uncertainty, drift checks, and operational alerting.
- No live broker connection or order submission exists in these modules.

## Tests

    python -m pip install -e ".[dev]"
    python -m pytest -q
