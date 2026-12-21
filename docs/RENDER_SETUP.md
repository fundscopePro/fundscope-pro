# Render backend service setup

This repository includes a Render Blueprint for the FastAPI Docker service.

## Before creating the service
- Create the managed PostgreSQL database first.
- Keep the database private and use the provider's connection string with TLS.
- Set the connection string as the Render secret environment variable `DATABASE_URL`; never commit it.
- Set `CORS_ORIGINS` to the exact deployed frontend origin (for example, the Vercel production domain), without a trailing slash.
- Confirm a durable private object-storage adapter is implemented and configured before enabling ingestion. The current local archive intentionally refuses production mode.
- Keep auto-deploy disabled until the database, storage and secrets are configured and the migration plan is reviewed.

## Blueprint behavior
- Builds the Docker image from `backend/Dockerfile`.
- Uses `/health` for platform liveness checks.
- Does not provision a database, storage bucket, or secrets.
- Does not run database migrations or enable scheduled ingestion automatically.

## First deployment sequence
1. Create and validate the managed PostgreSQL database.
2. Create the Render web service from this Blueprint.
3. Add `DATABASE_URL` and `CORS_ORIGINS` as secret/environment values in Render.
4. Deploy the API with ingestion still disabled.
5. Run Alembic migrations as an explicitly controlled one-off step after confirming backups.
6. Verify `/health` and `/readyz`.
