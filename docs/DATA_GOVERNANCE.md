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
