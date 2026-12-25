# NAV data quality controls

The quality-check service records mechanical validation results in `data_quality_checks`. Freshness is evaluated using the `Asia/Kolkata` calendar date, consistent with AMFI NAV effective dates; future-dated observations fail the freshness check instead of appearing fresh. Naive check timestamps are treated as UTC for backwards compatibility.

Checks include:
- NAV is a positive finite decimal.
- Raw source value agrees with the normalized NAV.
- Latest available NAV date is within a configurable freshness window (default: five calendar days).

Before registering archive metadata or allowing parsing, the archival service independently recomputes SHA-256 and byte length from the exact in-memory source bytes and compares both with the adapter response. An empty storage key or any mismatch fails the run; adapter-reported integrity metadata is never trusted on its own.

An ingestion attempt is committed before the archive operation begins so that durable-storage outages are recorded as failed runs. Scheme and NAV writes remain blocked until the exact source payload is archived and its metadata reference is committed. Archive failures therefore leave an auditable failed run with no archive reference and no financial writes.

Every successfully archived ingestion run stores a direct nullable foreign-key reference to the exact raw-source archive metadata row. This makes successful and failed runs traceable to the archived payload; the archive metadata remains retained independently of NAV transaction rollback.

The ingestion boundary also rejects any repeated provider scheme code within one feed snapshot before scheme or NAV writes. Identical duplicates and conflicting duplicates both fail the complete feed; the archived raw payload and failed ingestion run remain traceable, while the NAV transaction is rolled back. This is a structural feed-integrity guard, not a claim that row counts prove source completeness.

A passing result is **not** an independent source reconciliation and never upgrades an observation to `verified`. Stale data is a warning; malformed or inconsistent values are failures. Checks are persisted with provider, dataset, entity, severity, observed/expected values and check timestamp.

The service is intentionally not exposed as a public API or scheduler yet. It must be called by a controlled operational job after the database and durable archive are configured.
