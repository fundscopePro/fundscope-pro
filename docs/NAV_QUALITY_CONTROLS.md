# NAV data quality controls

The quality-check service records mechanical validation results in `data_quality_checks`:
- NAV is a positive finite decimal.
- Raw source value agrees with the normalized NAV.
- Latest available NAV date is within a configurable freshness window (default: five calendar days).

The ingestion boundary also rejects any repeated provider scheme code within one feed snapshot before scheme or NAV writes. Identical duplicates and conflicting duplicates both fail the complete feed; the archived raw payload and failed ingestion run remain traceable, while the NAV transaction is rolled back. This is a structural feed-integrity guard, not a claim that row counts prove source completeness.\n\nA passing result is **not** an independent source reconciliation and never upgrades an observation to `verified`. Stale data is a warning; malformed or inconsistent values are failures. Checks are persisted with provider, dataset, entity, severity, observed/expected values and check timestamp.

The service is intentionally not exposed as a public API or scheduler yet. It must be called by a controlled operational job after the database and durable archive are configured.
