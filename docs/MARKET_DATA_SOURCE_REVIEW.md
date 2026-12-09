# Market Data Source Review

Review date: 2026-12-09

## Decision summary

No live provider is approved for ingestion yet. Technical documentation or public reachability alone does not establish permission for automated collection, retention, redistribution, or commercial use.

| Candidate | Evidence found | Potential role | Current decision |
|---|---|---|---|
| TSETMC REST API | A 2026-12-06 announcement attributed to Tehran Securities Exchange Technology Management says a new REST API is available and points developers to https://api.tsetmc.com/docs/ | Primary candidate for exchange instruments, quotes, daily history, trading state, and market data, subject to actual documented endpoint coverage | Investigate official docs and obtain written/current terms or confirmation of permitted use before adapter implementation |
| Codal | Codal is the issuer disclosure destination; current research did not establish a documented public API with stable developer terms | Primary source of issuer filings and financial disclosures, preferably through a documented/authorized interface or licensed vendor | Do not integrate undocumented search/page endpoints as a production provider |
| Fundai | Vendor-published API documentation describes market-wide data, instruments, technical indicators, market flow, depth, trades, and financial statements; its terms distinguish personal and commercial use and list credit-based pricing | Potential paid provider or fallback, subject to account-level terms, coverage and SLA review | Candidate only; no key or live adapter committed |
| Open-source connectors | Public repositories can illustrate parsing and normalization patterns, but their endpoints may be unofficial and their licenses differ | Architecture research and offline fixtures only | Do not treat a connector's existence as permission to reuse its upstream access method or code |

## Source-specific findings

### TSETMC

The public announcement dated 2026-12-06 reports a new REST API, continued support for the previous SOAP service for a transition period, and directs developers to the API documentation. The documentation URL was not independently retrievable during this review, so endpoint schemas, authentication, rate limits, retention rights, redistribution rights, and permitted automation remain unverified.

Required before implementation:
- Obtain and archive the current official API documentation and applicable terms.
- Confirm which endpoints cover all listed Bourse and Farabourse instruments.
- Confirm historical depth, intraday quotes, trade prints, IPO subscription details, and correction/revision behavior.
- Confirm rate limits, authentication, service availability, and data licensing.
- Record source publication time separately from retrieval time.
- Validate symbol identifiers and rial/toman units against independent official records.

### Codal

Codal remains the intended primary disclosure source for issuer reports. This review did not verify a documented public developer API with stable service guarantees and explicit automated-use terms. Third-party projects describe using website search/page interfaces, but those are not sufficient evidence of official API authorization.

Required before implementation:
- Seek official documentation or written permission for automated access.
- Prefer a licensed vendor feed if official access terms are unclear.
- Preserve filing identifier, publisher, publication timestamp, amendment/correction links, and original document hash.
- Never infer missing financial values from incomplete PDFs or stale cached records.

### Fundai

Fundai's developer page advertises a key-authenticated API and credit-based pricing. It states that some datasets are limited to personal/non-commercial use while specified market-wide and technical datasets have different commercial-use terms. These are vendor statements and must be checked against the current contract and the exact intended use.

Required before implementation:
- Confirm the user's personal-use scope and any redistribution or multi-user restrictions.
- Confirm coverage of all instruments, exchanges, IPO events, and required historical periods.
- Confirm source lineage, timestamps, stale-data flags, correction policy, limits, SLA, and credit costs.
- Keep API keys server-side in a secret manager; never place keys in GitHub, browser bundles, or APKs.

## Provider approval checklist

A provider may be allowlisted only after all items are reviewed:
1. Publisher identity and authorization evidence recorded.
2. Applicable terms/license reviewed for automated access, storage, personal use, and redistribution.
3. Documented endpoint schema and version captured.
4. Authentication, quotas, rate limits, and failure behavior documented.
5. Source timestamps, timezone, currency units, identifier mapping, and correction semantics validated.
6. Sample payloads stored as sanitized offline fixtures with hashes.
7. Freshness and completeness checks pass for representative Bourse and Farabourse instruments.
8. Provider-specific contract tests pass.
9. Secrets are kept outside source control and client applications.
10. Fail-closed behavior is verified for stale, missing, conflicting, or malformed data.

## Implementation order

1. Review the official TSETMC REST documentation and permissions.
2. If permitted, implement a read-only TSETMC adapter behind the existing MarketDataProvider protocol.
3. Evaluate Codal access separately; use an authorized vendor if no official automated interface is confirmed.
4. Evaluate Fundai as a paid fallback/secondary source after terms and costs are confirmed.
5. Compare overlapping values and timestamps before enabling any provider for decision support.

## Safety boundary

This document is a research register, not approval to access any endpoint. No live HTTP adapter, scraping routine, broker integration, or order submission is authorized by this review. IPO order execution remains disabled until Mofid provides current, explicit, documented authorization and the system passes staged safety tests.
