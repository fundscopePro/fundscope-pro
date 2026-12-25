# Data governance and quality

## Non-negotiable rules
1. No synthetic financial values in development, staging or production UI.
2. Every displayed financial value resolves to a source observation.
3. Preserve original source payloads and raw values.
4. Distinguish effective date from retrieval time.
5. Store financial values as decimal/numeric, never binary float.
6. Keep plan, option and ISIN identifiers separate.
7. Never overwrite source history when a provider corrects a value.
8. Record provider licence and permitted use before ingestion or display.

## Minimum observation metadata
Provider and source locator; provider and canonical entity identifiers; effective date and retrieval timestamp; raw and normalised value; parser/schema version; validation state and reason; immutable raw payload reference.

## Quality checks
Schema and required fields; positive finite NAV and valid date; duplicate and identifier collision detection; scheme/plan/option/ISIN consistency; freshness by provider and dataset; unexpected value-change checks; cross-source comparison only where sources are independent.

## Discrepancy policy
Retain conflicting observations, label the discrepancy and use documented precedence only for explicitly defined use cases. Never silently choose a value.

## Implementation status and production gate

This document defines required controls; it is not evidence that every control is implemented or that a provider licence has been obtained.

### Implemented in the current NAV foundation

- Raw provider payloads are archived before parsing and financial writes.
- Archive hash and byte size are independently checked against the exact source bytes.
- Ingestion runs link to their archived payload metadata.
- Failed archive attempts remain auditable.
- NAV observations retain provider, source URL, effective date, retrieval timestamp, raw value, parser version and a quality state.
- Automated tests cover parser/feed validation, duplicate rejection, idempotency, archive failure, integrity mismatch and rollback after a mid-transaction failure.

### Outstanding controls — production ingestion remains blocked

1. **Provider permissions register:** obtain and review the applicable AMFI terms and any AMC/exchange/vendor licences; record permitted storage, transformation, display, redistribution, retention and attribution. A public endpoint alone is not a licence determination.
2. **Retention and deletion policy:** define retention periods for raw payloads, normalized observations, logs and backups; document legal holds, deletion approvals and backup expiry. No automated deletion job is authorized until this policy is approved.
3. **Correction and reconciliation history:** implement append-only source observations and explicit reconciliation/correction events. The current NAV conflict path flags a changed value and retains the prior NAV, but it does not yet provide a complete reviewer workflow or immutable correction ledger.
4. **Verification semantics:** keep mechanically valid observations unverified until a documented independent-source or authoritative review process approves them. AMFI being a primary publisher does not by itself mean every platform quality gate has passed.
5. **Operational controls:** define alerting, run ownership, retry limits, incident response, restore testing, migration rollback, access review and audit-log retention.
6. **Display policy:** ensure every future financial value can expose its source, effective date, retrieved time, quality state and methodology; suppress stale, discrepant or unverified values where the relevant product policy requires it.
7. **Security and privacy:** approve role-based access, least-privilege service credentials, private object access, user-data retention and audit trails before portfolio or advisor-client features are released.

### Release rule

No production MF or SIF ingestion, scheduled ingestion, public financial-data display, or third-party data integration is authorized solely by passing CI or a connectivity preflight. Each requires the applicable source-permission review, operational acceptance, and explicit release approval. Production ingestion additionally requires a separate explicit user authorization for the specific dataset and run.
