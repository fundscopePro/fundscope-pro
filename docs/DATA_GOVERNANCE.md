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

## Observation trust-state semantics
- `unverified`: default state for a newly ingested observation until the required checks are complete.
- `verified`: authoritative primary-source validation has established scheme identity, effective date, schema conformity and raw-payload integrity, with applicable quality controls passing.
- `cross_checked`: an eligible, genuinely independent source agrees with the primary-source observation. Syndicated copies and republished copies do not qualify.
- `discrepancy`: conflicting observations exist; retain the previous value and surface the conflict for reconciliation.
- `stale`: the observation fails a documented provider/dataset freshness rule.
- A successful parser or ingestion run does not automatically promote NAV observations to `verified` or `cross_checked`.

## Scheme lifecycle state
- A scheme's `active` flag is a governed lifecycle state, not a side effect of receiving a NAV row.
- A new scheme discovered in an accepted authoritative feed may be created as active.
- Subsequent feed presence or metadata refresh must not silently reactivate a scheme that was explicitly marked inactive.
- Reactivation requires a separate, auditable lifecycle reconciliation based on authoritative evidence; historical feed replay must not change lifecycle state.
- Feed absence alone must not be treated as proof of discontinuation.

## Implementation status and production gate

This document defines required controls; it is not evidence that every control is implemented or that a provider licence has been obtained.

### Implemented in the current NAV foundation

- Raw provider payloads are archived before parsing and financial writes.
- Archive hash and byte size are independently checked against the exact source bytes.
- Ingestion runs link to their archived payload metadata; NAV observations link directly to the archive metadata row.
- Failed archive attempts remain auditable.
- NAV observations retain provider, source URL, effective date, retrieval timestamp, raw value, parser version and a quality state.
- Scheme metadata and identifier changes are retained as effective-dated history; migration `0011` enables RLS and database-enforced append-only protection for `scheme_metadata_snapshots`.
- Automated tests cover parser/feed validation, duplicate rejection, idempotency, archive failure, integrity mismatch and rollback after a mid-transaction failure.
- PostgreSQL privilege-hardening migration `0008_public_schema_acl`, NAV reconciliation ledger migration `0009_nav_reconciliation_ledger`, platform role event migration `0010_platform_role_events`, and scheme metadata hardening migration `0011_scheme_metadata_hardening` are merged and PostgreSQL 17 CI-tested, but none is applied to production.
- Migration `0009` adds immutable source candidates keyed to exact archives, cases scoped by scheme/date/dataset/currency, and decision events preserving actor subject and rationale. AMFI ingestion now captures each parsed NAV candidate only after archive verification, links canonical NAV rows to exact evidence, and opens/reopens discrepancy cases with idempotent events. Replay does not duplicate evidence or audit events.
- The Data Steward APIs and UI are implemented in code: authorized reviewers can inspect source provenance, accept/reject pending candidates with a rationale, and preserve immutable event history. Accepting a candidate updates the matching provider's canonical NAV projection but keeps its trust state `unverified` until independent validation/corroboration requirements are met.
- Migration `0010` stores immutable platform role grant/revoke events. Platform-admin-only APIs and UI support role inspection and assignment; the first platform administrator is bootstrapped only by a separately confirmed manual production workflow. No role has yet been bootstrapped in production.

### Outstanding controls — production ingestion remains blocked

1. **Provider permissions register:** obtain and review the applicable AMFI terms and any AMC/exchange/vendor licences; record permitted storage, transformation, display, redistribution, retention and attribution. A public endpoint alone is not a licence determination.
2. **Retention and deletion policy:** define retention periods for raw payloads, normalized observations, logs and backups; document legal holds, deletion approvals and backup expiry. No automated deletion job is authorized until this policy is approved.
3. **Production reconciliation activation:** after the approved migrations and backend release, bootstrap the first platform administrator, assign a data-steward role, and test accept/reject, idempotency, audit history and canonical projection behavior against an explicitly approved controlled dataset. The application workflow is implemented but not deployed or activated in production.
4. **Verification semantics:** keep mechanically valid observations unverified until a documented independent-source or authoritative review process approves them. A primary publisher feed alone does not mean every platform quality gate has passed.
5. **Operational controls:** define alerting, run ownership, retry limits, incident response, restore testing, migration rollback, access review and audit-log retention.
6. **Display policy:** ensure every future financial value can expose its source, effective date, retrieved time, quality state and methodology; suppress stale, discrepant or unverified values where the relevant product policy requires it.
7. **Security and privacy:** complete tenant/object-level authorization, least-privilege service credentials, private object access, user-data retention and audit trails before portfolio or advisor-client features are released. Public catalogue access must never expose private user or client records.

### Release rule

No production MF or SIF ingestion, scheduled ingestion, public financial-data display, or third-party data integration is authorized solely by passing CI or a connectivity preflight. Each requires the applicable source-permission review, operational acceptance, and explicit release approval. Production ingestion additionally requires a separate explicit user authorization for the specific dataset and run.


### Authenticated NAV review workflow

- Migration `0010_platform_role_events` records server-owned role grants and revocations as immutable events; there is no unauthenticated or self-service role-grant endpoint. The administrative API requires an existing platform_admin.
- Data-steward APIs list discrepancy cases, expose safe candidate provenance and audit history, and accept/reject pending candidates with a reviewer identity, reason and idempotency key.
- Acceptance updates only the matching provider's canonical NAV projection and links it to the selected source observation. Rejection retains the current canonical value.
- A case closes only after all pending discrepancy candidates have decisions. Accepting a candidate while other candidates remain pending is rejected.
- A reviewer decision does not automatically set the NAV trust state to `verified`; selected values remain `unverified` until independent source validation/corroboration requirements are met.
- The API does not expose raw archive storage keys. Production migrations and reviewer-role bootstrap remain separately gated.


### Platform role administration

- Platform roles can be granted/revoked only by an existing `platform_admin` through a server-protected endpoint.
- The API verifies the target UUID against Supabase Auth Admin, requires a confirmed email/phone identity and rejects anonymous sessions.
- Role changes require a meaningful reason and idempotency key; each change is an append-only event.
- The last active platform administrator cannot be revoked. PostgreSQL role changes are serialized to protect this invariant.
- Initial platform-admin bootstrap is a separate one-time, manually dispatched workflow protected by the GitHub `production` environment and exact confirmation. It is not run by CI or automatically.


- Platform administrators can inspect a verified account's current role set and latest 100 role-audit events through a protected read endpoint. The frontend administration panel is visible only to a server-assigned platform administrator.


### Production state verified 2026-12-26

- The production Supabase database remains at Alembic revision `0003_data_quality_checks`; migrations `0004–0011` are present in main and CI-tested but have not been applied.
- The Render API remains on older deployment commit `445ab164` with `autoDeploy=false`; the current auth, role and reconciliation APIs are not live.
- The Vercel production frontend is at commit `65944c3` and includes the Data Steward workspace shell. It cannot perform privileged API actions until the backend and schema are updated.
- Vercel project public Supabase URL and publishable key are configured for Production, Preview and Development. Supabase Auth Site URL/redirect configuration and custom SMTP delivery still require dashboard verification.
- No production role has been bootstrapped, and no production MF/SIF NAV ingestion has been performed or authorized.
