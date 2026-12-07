# Integrated IPO Analysis

`engine/ipo_analysis.py` combines an imported offer record with source
verification/freshness, currency consistency, available capital, the user's
capital limit, buying power, offer quantity limits, and optional risk flags.

## Result meanings

- `ready_for_human_review`: the supplied record passes the configured local
  gates and the suggested quantity fits all three budget constraints. A person
  must still review and approve it.
- `blocked`: one or more gates failed. The result includes machine-readable
  reason strings. A zero affordable quantity is never promoted to ready.

The suggested quantity is capped by the minimum of available capital, the
user's configured capital limit, and current buying power. All monetary values
are `Decimal` values and must use the same explicit `IRR` or `IRT` unit as
the offer.

## Important limits

This module does not estimate future profit, predict listing performance,
fetch or authenticate source data independently, connect to Mofid, or submit
orders. The caller must supply trustworthy current buying-power data. A
ready result is only permission to display a draft for human review, not
permission to place a live order.

## Test

```bash
python -m pytest -q
```
