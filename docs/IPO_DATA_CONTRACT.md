# IPO Data Contract

## Principle
The analysis engine must distinguish verified source data from user-entered assumptions. It must never invent an IPO price, quantity cap, subscription window, or market status.

## Required offer fields
| Field | Type | Rule |
|---|---|---|
| symbol | string | Official symbol or a clearly marked temporary identifier |
| offer_price | decimal | Positive; preserve the source currency/unit |
| max_quantity_per_person | integer | Positive and sourced from the official announcement |
| minimum_quantity | integer | Positive; default to 1 only when the announcement does not impose a minimum |

## Source metadata required before production use
Every imported value should carry:
- source organization and source URL/document reference;
- publication time and retrieval time, including timezone;
- whether the value is official, broker-displayed, or manually entered;
- raw source value and normalized value;
- validation status and reviewer/audit reference.

## Data freshness and conflict handling
- Expired or stale data must be marked stale, not silently reused.
- Conflicting official announcements must block order preparation until reviewed.
- Missing price or quantity limits must block sizing.
- Market-open state and order-window timing must come from a trusted, authorized source.
- Never infer the second-day schedule from a prior IPO.

## Monetary precision
Use decimal arithmetic for all prices and amounts. Do not use binary floating-point for order calculations. Currency units (rial/toman) must be explicit in the data model and UI.

## Current implementation boundary
The current `engine/ipo.py` accepts validated values supplied by the caller. It does not fetch, verify, or store live market data. The simulator is not connected to Mofid or any exchange.
