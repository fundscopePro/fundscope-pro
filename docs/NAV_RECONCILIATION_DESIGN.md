# NAV source-observation and reconciliation design

## Status

Design proposal only. This document does not create database objects, change ingestion behavior, apply migrations, or authorize production ingestion. The current canonical NAV table and its existing conflict safeguards remain unchanged until a separately reviewed implementation PR is accepted.

## Problem to solve

The current NAV foundation stores a canonical observation per scheme, effective date, and provider. When a later feed conflicts with an existing value, the system must not silently overwrite the earlier value. However, a complete reviewer workflow needs a durable record of every candidate value and every decision, including candidates that were not selected.

## Design principles

1. **Append-only evidence:** never edit or delete a captured source candidate to make it agree with a later value.
2. **Separate evidence from decision:** source observations describe what a provider published; reconciliation events describe what the platform decided to do with that evidence.
3. **No implicit verification:** successful parsing, archive integrity, or source authority alone must not silently mark an observation verified.
4. **Traceability:** every candidate must link to its provider, exact raw archive, ingestion run, source locator, parser version, effective date, retrieval time, raw value, and normalized value.
5. **Human-readable rationale:** every manual accept, reject, supersede, or reopen action must include an actor and a reason.
6. **Dataset separation:** MF and SIF records must retain their dataset/fund type and must not be reconciled across incompatible product universes.
7. **No destructive correction:** a correction changes the current decision/projection; it does not rewrite historical source evidence or erase prior decisions.

## Proposed logical model

### 1. nav_source_observations

One immutable row for each NAV candidate parsed from a specific archived source payload.

Required fields:
- `id` primary key.
- `scheme_id`, `provider_id`, and `provider_code`.
- `dataset` / `fund_type` (`mutual_fund` or `sif`).
- `effective_date` and `retrieved_at` (UTC).
- `source_url` and `raw_source_archive_id` (required foreign key).
- `ingestion_run_id` (nullable only for explicitly documented manual evidence imports).
- `raw_value` as received and `nav` as exact decimal/numeric.
- `currency`, `parser_version`, and a stable source-row fingerprint.
- `created_at` and a validation outcome/reason.

Idempotency should be based on the archive identity plus a stable row fingerprint, not only on scheme/date/value. Two distinct archived payloads that publish different values for the same effective date must both be retained as separate evidence.

### 2. nav_reconciliation_cases

A case groups candidate observations for one canonical scheme and effective date within one dataset/currency scope. It should expose `open`, `resolved`, and `reopened` lifecycle states without deleting prior history.

Required fields include the scheme, effective date, dataset, currency, current lifecycle state, opened timestamp, and last activity timestamp. A uniqueness strategy must be selected carefully so a reopened case reuses its history rather than creating an ambiguous duplicate.

### 3. nav_reconciliation_events

An append-only event stream for every decision and lifecycle transition.

Event types should include `candidate_added`, `marked_discrepant`, `accepted`, `rejected`, `superseded`, `reopened`, and `case_closed`. Each event records the case, candidate observation where applicable, action, actor identity/type, reason, timestamp, and optional evidence/reference.

Events are never updated or deleted through application workflows. A later correction is a new event that supersedes the previous decision in the derived current state.

## Canonical NAV projection

Keep the existing `nav_observations` endpoint/table as the read model for accepted canonical NAV values during the first implementation. Add a nullable `source_observation_id` foreign key so new canonical rows identify the exact evidence row selected. Existing rows remain readable with a null link until a separately designed backfill can prove an unambiguous match.

The current projection must not be updated merely because a new candidate arrived. It changes only after a permitted reconciliation transition. The API must expose the selected source observation, trust state, and reconciliation status without exposing private storage keys.

## Decision policy

- A new candidate matching an existing candidate may be marked as corroborating evidence only when the sources are genuinely independent under the source registry policy.
- A changed value for the same scheme/date/provider creates or updates an open discrepancy case; it does not overwrite the current canonical NAV.
- An authorized reviewer may accept or reject a candidate only with a reason. The decision event records the authenticated actor.
- A rejected candidate remains visible in the audit trail and cannot be silently reintroduced by replaying the same archive.
- Reopening a closed case requires a new event and preserves the previous resolution.
- Automated checks may flag, group, and recommend; they must not impersonate a human reviewer or promote trust state without an explicitly approved deterministic policy.

## Security and access boundaries

- Public users may read only the approved canonical NAV projection and the public subset of provenance.
- Only authenticated, explicitly authorized data stewards may review or resolve discrepancy cases.
- Reviewer permissions must be object-scoped and tested; public catalogue access must not grant write access.
- Service credentials used by ingestion must not be interchangeable with reviewer identities.
- Raw archive storage keys and private object URLs must never be returned by public APIs.
- Database privileges and row-level security must be reviewed for every new table. Migration 0008's current ACL posture must be extended deliberately; do not assume new tables inherit the intended grants.
- Event immutability should be enforced beyond UI convention, using database privileges and, where justified, database triggers or a restricted write function.

## Migration and rollout sequence

1. Add source-observation, case, and event tables with foreign keys and indexes; do not alter or delete existing NAV rows.
2. Add nullable source-observation linkage to the canonical NAV projection.
3. Extend ingestion in a separate PR to persist candidates only after the exact raw archive is verified and linked.
4. Add deterministic case creation and candidate grouping with idempotent replay tests.
5. Add authenticated reviewer authorization and append-only decision commands; keep public read APIs unchanged.
6. Add a reconciliation API and reviewer UI only after the identity/role model and object-level authorization tests are complete.
7. Backfill legacy NAV-to-source-observation links only where the archive and source row can be matched unambiguously; otherwise retain null and document the gap.
8. Enable production behavior only after reviewed migrations, source-permission approval, operational runbooks, and separate explicit release authorization.

## Required tests and acceptance criteria

- Multiple conflicting candidates for the same scheme/date/provider are retained without overwriting one another.
- Replaying the same archived payload is idempotent and does not create duplicate candidates or duplicate decision events.
- A different archive containing a changed value is retained as a new candidate and opens/updates a discrepancy case.
- Accept/reject/reopen operations append events and never mutate prior events.
- Unauthorized users cannot list or resolve private cases; one user's or advisor tenant's cases cannot leak to another.
- Public APIs expose only the approved projection and safe provenance fields.
- SIF and MF candidate sets remain isolated.
- Archive failure prevents candidate persistence; a candidate cannot exist without verified archive metadata.
- Existing NAV history, old archive links, and current public response contracts remain backward-compatible.
- Migration upgrade/downgrade behavior is tested on PostgreSQL; downgrade must not silently delete audit evidence.

## Explicit non-goals

- No production MF/SIF feed fetch or ingestion.
- No automatic promotion of observations to `verified`.
- No personalized investment advice or recommendation engine.
- No public disclosure of raw archive storage keys.
- No automatic deletion or mutation of historical evidence.

## Open implementation decisions

Before coding the schema, confirm whether the canonical NAV projection should remain a separate table or become a view over accepted source observations; whether a reviewer can accept a candidate from a secondary provider; and which authenticated role/tenant model will govern data stewards. These choices affect foreign keys, constraints, and authorization policies and should be settled in the implementation design review.