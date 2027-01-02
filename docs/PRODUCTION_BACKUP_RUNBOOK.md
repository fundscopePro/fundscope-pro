# FundScope Pro — Production database backup runbook

## Purpose

Create an owner-triggered, encrypted logical backup before a production schema migration. This workflow is read-only against Supabase: it exports database roles, schema and data, encrypts the archive, verifies that it can be decrypted and listed, and uploads only the encrypted archive as a GitHub Actions artifact.

It does not run migrations, write financial data, trigger AMFI ingestion, or change Supabase settings.

## One-time owner setup

In GitHub, open **Settings → Environments → production** and add this environment secret:

- Name: `BACKUP_ENCRYPTION_PASSPHRASE`
- Value: a randomly generated secret of at least 32 characters, created and retained in a password manager.

Keep this passphrase separate from the backup artifact. Never commit it, paste it into an issue/PR, or expose it in workflow logs. The workflow also requires the existing `PRODUCTION_DATABASE_URL` environment secret used by the production migration workflow.

## Create a backup

1. Open the repository's **Actions** tab.
2. Select **Production database backup**.
3. Choose **Run workflow**, select branch `main`, enter `BACKUP`, and run it.
4. Wait for the workflow to complete successfully.
5. Download the `fundscope-production-backup-<run-id>` artifact and store the encrypted `.tar.gz.gpg` file somewhere separate from GitHub. Retain its `.sha256` sidecar and the passphrase separately. The archive uses GPG symmetric AES-256 encryption with integrity protection. The workflow itself verifies decryption, archive integrity and SHA-256; you do not need to install GPG or use a terminal on your PC just to keep the backup.

The artifact expires after 30 days, so download it promptly.

## Scope and safety checks

The workflow records the PostgreSQL version, Alembic revision and Storage bucket configuration in the encrypted manifest. It refuses to run if either `auth.users` or `storage.objects` contains rows, because the Supabase CLI logical dump excludes Supabase-managed Auth and Storage schemas and does not export Storage object bytes. The previously retained backup was created before the first production Auth account was registered and therefore reflects the earlier zero-user state. A current read-only inventory on 2027-01-02 found 1 Auth user and 0 Storage objects. Until an approved Auth-aware backup method is implemented, the existing workflow will correctly refuse to create a new backup. The isolated restore drill passed for this older pre-registration artifact only; it does not contain or recover the current Auth user. Do not treat it as a backup of the current Auth state.

The backup contains:
- Custom database roles.
- User-managed database schema.
- User-managed database table data.
- A manifest with revision, database version, Auth/Storage counts and Storage bucket settings.
- Restore notes.

It does not contain Supabase project settings, Auth provider configuration, API keys, Edge Functions, project secrets, or Storage object bytes. It is a logical database backup, not a complete project clone. The historical artifact at revision `0013_nav_evidence_truncate` has now passed an isolated application-database restore drill (GitHub Actions run [53304909719](https://github.com/fundscopePro/fundscope-pro/actions/runs/53304909719)): 13 public tables restored and the Alembic revision matched the manifest. The drill excluded non-public schema data and does not validate Auth-user, Storage-object, project-settings, Edge Function, secret, or provider-configuration recovery. Do not describe it as a full Supabase project restore.

## Migration gate

Only after the backup workflow succeeds, the owner checks the GitHub Actions summary for the captured Alembic revision and successful GPG/SHA-256 verification, downloads and retains the encrypted artifact plus its sidecar, and keeps the passphrase separately. Confirm the summary revision matches the live production revision. No local terminal is required for this verification.

Then, and only then, the owner may manually dispatch **Production database migration** from `main`, enter `MIGRATE` and `BACKUP VERIFIED` exactly, and provide a meaningful change reason. That workflow independently verifies the live starting revision is exactly `0013_nav_evidence_truncate` and the repository head is `0014_database_linter_hardening`.

A generic “continue” is not production migration authorization. Live MF/SIF ingestion remains separately paused and requires its own explicit authorization.
