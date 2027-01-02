# Isolated production backup restore drill

## Purpose and safety boundary

The **Isolated production backup restore drill** workflow downloads one previously uploaded encrypted backup artifact, verifies its SHA-256 sidecar, decrypts it with the GitHub production-environment passphrase, and restores the logical database into a disposable Supabase PostgreSQL container running only inside that GitHub Actions job.

It does not connect to the production database, create or modify a Supabase project, change Auth users, change production roles, run migrations against production, or touch the older unrelated Supabase project. The temporary PostgreSQL service is discarded when the job ends.

## Current historical artifact

The default source run is `52809807294`, artifact `fundscope-production-backup-52809807294`. It was created at Alembic revision `0013_nav_evidence_truncate`, before production migration 0014 and remains subject to GitHub's artifact expiration date. The workflow validates the manifest before attempting restore.

**Important limitation:** this backup predates the first production Supabase Auth account. It has zero Auth users and zero Storage objects. The drill proves only that the encrypted logical database archive can be decrypted and restored; it does not prove Auth-user, Storage-object, Supabase project-settings, Edge Function, secret, or email-provider recovery. Do not describe it as a complete Supabase project recovery test.

## Latest verified result (2027-01-02)

- GitHub Actions run: [#6 / 53304909719](https://github.com/fundscopePro/fundscope-pro/actions/runs/53304909719), completed successfully on workflow commit `e9ad9d299bc08b10eacee3caeb1fc1f0802649c1`.
- All 13 job steps passed, including artifact download, SHA-256 verification, authenticated decryption, manifest validation, managed-role reconciliation, public-data filtering, restore and post-restore checks.
- Restored Alembic revision: `0013_nav_evidence_truncate` (matches the selected historical backup manifest).
- Restored public base tables: `13`.
- Scope: the run restored the historical public/application database data into disposable PostgreSQL. It deliberately excluded data rows from non-public schemas. It does not validate the current production Auth user or full Supabase platform recovery.

## Run the drill

1. Merge the workflow and this runbook to `main`.
2. Open GitHub **Actions → Isolated production backup restore drill → Run workflow**.
3. Select branch `main`.
4. Enter `RESTORE-DRILL` in the confirmation field.
5. Keep source run ID `52809807294` unless intentionally testing another retained artifact from this repository.
6. Run the workflow and approve the protected `production` environment if GitHub requests it.
7. Confirm the job reports checksum verification, authenticated GPG decryption, manifest validation, successful restore, and the final Alembic revision/table-count checks.

The workflow needs the existing production-environment secret `BACKUP_ENCRYPTION_PASSPHRASE`. It does not need `PRODUCTION_DATABASE_URL`, Supabase service-role keys, or any production database credential.

## Success criteria

- Artifact checksum matches its sidecar.
- GPG authenticated decryption succeeds.
- Manifest revision is exactly `0013_nav_evidence_truncate` (the selected artifact's actual snapshot) and PostgreSQL major version is 17.
- Manifest confirms zero Auth users and zero Storage objects for this historical artifact.
- Roles, schema and application data restore into the disposable Supabase PostgreSQL target; all non-`public` schema data rows (including managed `auth.*`, `storage.*`, `realtime.*`, `vault.*` and extension schemas) are excluded from this application-data drill; `public` application data remains included. The workflow self-tests its COPY-block filter before processing the dump.
- The restored Alembic revision exactly matches the backup manifest and the public table inventory passes verification.

A successful drill is evidence for this specific historical logical backup and restore target only. Because the selected backup is at revision `0013_nav_evidence_truncate`, it is not a current backup of production at revision `0014_database_linter_hardening` and predates the first Auth user. It does not remove the need to implement and verify a current Auth-aware backup path before the next production migration.
