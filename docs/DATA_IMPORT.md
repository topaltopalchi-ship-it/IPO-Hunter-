# IPO Data Import

## Purpose
`engine/ipo_data.py` imports a single JSON offer record with explicit source provenance. It performs no network requests and does not scrape broker pages.

## JSON contract
Example (replace every example value with the current official announcement):

```json
{
  "symbol": "IPO1",
  "offer_price": "12500.50",
  "max_quantity_per_person": 300,
  "minimum_quantity": 1,
  "currency_unit": "IRR",
  "source": {
    "source_name": "Official exchange announcement",
    "source_reference": "https://example.invalid/ipo/notice-1",
    "published_at": "2026-12-07T08:00:00Z",
    "retrieved_at": "2026-12-07T08:30:00Z",
    "source_kind": "official",
    "verification_status": "verified",
    "reviewer_reference": "human-review-id"
  }
}
```

- Monetary values must be quoted decimal strings, never JSON floating-point numbers.
- `currency_unit` is mandatory: `IRR` (rial) or `IRT` (toman).
- Timestamps must be ISO-8601 and include a timezone.
- `source_kind` is `official`, `broker_displayed`, or `manual`.
- `verification_status` is `verified`, `unverified`, or `conflicted`.

## Order-preparation and currency gates
`IPOOfferRecord.order_readiness(now, max_age)` permits further human review only when the source is official, verified, and fresh. Conflicted, unverified, broker-displayed, manual, future-retrieved, or stale data is blocked.

`IPOOfferRecord.calculate_quantity(...)` also requires the capital unit to exactly match the offer unit. The importer does not silently convert rial to toman or vice versa. A mismatch is rejected rather than risking a 10x sizing error.

These are conservative software checks, not claims about exchange policy.

## Current limitations
- One JSON record at a time; no CSV import or live feed yet.
- The example URL and values above are placeholders, not real IPO data.
- A verified flag is an assertion recorded in the import; the importer does not independently authenticate the publisher. A human verification workflow and audit trail are still required.
- The import gate does not submit orders and does not establish that Mofid offers a supported API.
