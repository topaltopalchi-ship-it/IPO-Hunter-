# Explicit exchange trading calendar

The calendar store records a market-specific date, whether it is a trading day,
local session open/close times, IANA timezone, source identity/reference, and
the timestamp at which the record was observed.

## Fail-closed behavior

- No weekday-only assumption is used to declare the exchange open.
- No holiday is inferred from a generic weekend rule.
- A missing date record returns `unknown`; it must not authorize order dispatch.
- A verified holiday returns `holiday`.
- Market timezones are explicit store configuration (default `Asia/Tehran` for known Iranian markets), independent of calendar rows; deployments can override them.
- A calendar row whose timezone conflicts with the configured market timezone returns `unknown` and cannot authorize an order.
- Session state is calculated in the configured local timezone, not the device timezone.
- Session hours are supplied by the calendar publisher; they are not hardcoded.
- Calendar data must be reviewed for publisher authority, coverage, revision policy,
  and freshness before it is trusted for production decisions.

## States

`unknown`, `holiday`, `pre_open`, `open`, and `closed`.

This foundation does not yet include an official Iranian exchange calendar feed,
intraday breaks, special sessions, auction phases, or a broker order-window adapter.
Do not use it to submit live orders until these are implemented and verified.
