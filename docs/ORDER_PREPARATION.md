# Order Preparation Service

`engine/order_preparation.py` is the boundary between the IPO analysis result
and the persistent local order ledger.

## Workflow

1. Require an analysis status of `ready_for_human_review` and no unresolved
   reason flags.
2. Recheck symbol, currency, quantity, calculated order value, and effective
   budget against the imported offer.
3. Build an order intent using the offer price as the limit price.
4. Re-run configured `RiskLimits` and current buying-power validation.
5. Persist the intent as `DRAFT`, then atomically move it to `VALIDATED`
   with an audit event.

## Deliberate boundaries

The service does not transition an order to `APPROVED`, does not infer user
consent, and does not send anything to Mofid or an exchange. Human approval
must be a separate explicit action. A duplicate intent ID is rejected by the
SQLite primary key. Persistence errors are surfaced and never hidden by
generating a replacement ID.

## Test

```bash
python -m pytest -q
```
