# Paper Trading

## Purpose
Paper trading checks order preparation and risk controls without contacting a broker or exchange.

## Current behavior
- Accepts only an order intent in `draft` state.
- Checks price, quantity, configured capital limit, and available buying power.
- Rejects duplicate intent IDs within the simulator process.
- Creates a simulated fill at the intent's limit price.
- Reduces in-memory buying power by the simulated order value.
- Does not model queue priority, partial fills, exchange matching, fees, taxes, price movement, or real execution latency.

## Run tests locally
Requires Python 3.11 or newer.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

## Important limitations
The current registry and simulator are in-memory test components. They do not provide durable idempotency across restarts or multiple server instances. Production order management requires a transactional database, durable unique constraints, audit records, concurrency controls, and an authorized broker adapter.

A successful paper fill is not evidence that a real order would be accepted or filled.
