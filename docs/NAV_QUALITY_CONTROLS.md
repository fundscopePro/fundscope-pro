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

A passing mechanical check is **not** an independent source reconciliation and does not by itself upgrade an observation to `verified`. The default observation state remains `unverified`; promotion requires authoritative primary-source identity, date, schema and integrity validation. `cross_checked` additionally requires agreement with genuinely independent eligible evidence. Stale data is a warning; malformed or inconsistent values are failures.

Each ingestion run now persists linked audit checks for archive integrity, feed parsing, non-empty input, duplicate scheme-code integrity, NAV-date validation and atomic scheme/NAV persistence. Failed quality gates are retained against the failed run after transactional rollback. Conflicting NAV values create warning-level checks linked to the retained observation, and the previously stored NAV remains unchanged. The public transparency API exposes aggregate quality outcomes and recent run status without exposing credentials, raw storage keys or private archive objects.

The quality-check and ingestion services are invoked only by controlled operational workflows. Public transparency endpoints are read-only and do not start ingestion or mutate financial records.

## Public archive provenance
NAV history may expose the archived source payload's SHA-256 digest, byte size, archive timestamp and parser version when the matching archive record exists. These fields let readers verify payload identity without exposing the private storage key, bucket path, credentials or raw archive object. Legacy observations without a linked archive record remain explicitly unlinked.

## Referential archive linkage
New NAV observations store a nullable foreign key to the exact `raw_source_archives` metadata row. Migration `0007_nav_source_archive_link` backfills existing rows by matching the prior private storage-key reference and leaves unmatched legacy observations unlinked. Public NAV history joins through the foreign key and exposes only checksum/size/timestamp/parser metadata, never the storage key.

