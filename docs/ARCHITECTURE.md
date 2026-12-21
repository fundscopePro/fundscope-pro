# Fundscope Pro — Architecture

## System flow
Official/licensed providers -> provider adapters -> immutable raw archive -> parsing and canonicalisation -> quality checks and reconciliation -> PostgreSQL -> versioned analytics -> FastAPI -> React web application.

## Deployment units
- React + TypeScript + Vite web app.
- FastAPI stateless API.
- Separate background worker for ingestion and analytics.
- Scheduler for provider-specific refresh cadence.
- Managed PostgreSQL with backups and point-in-time recovery.
- Object storage for raw source payloads.
- Structured logs, error tracking and data-freshness alerts.

## Modular backend
`providers/` contains source adapters; `domain/` canonical entities and rules; `services/` ingestion, reconciliation and analytics; `api/` versioned routes and schemas; `db/` models, sessions and migrations; `jobs/` scheduled work.

Start as a modular monolith with separate worker processes. Split services only when scale justifies it.

## Canonical identity
Never identify a scheme by display name alone. Maintain canonical scheme IDs and provider-specific identifiers, including scheme codes and ISINs. Preserve plan, option, strategy, series and effective dates. Do not merge Direct/Regular or Growth/IDCW variants.

## Data lineage
Every observation retains provider, source locator, provider record ID if available, effective date, publication timestamp if available, retrieval timestamp, raw payload reference, parser version and quality state. Corrections are appended, not silently overwritten.

## Trust states
`verified_primary`, `cross_checked`, `discrepancy`, `stale`, `unverified`. Syndicated copies do not count as independent confirmation.

## Security
Provider credentials remain server-side. Use least privilege, auth and role checks, rate limits, encryption, audit logs, backups and secret management. Verify licensing and redistribution rights before commercial data is displayed.
