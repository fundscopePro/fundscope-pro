# Backend container deployment

The backend can be built as a standalone OCI container from the `backend/` directory:

```bash
docker build -t fundscope-api:local .
docker run --rm -p 8000:8000 --env-file .env fundscope-api:local
```

The container runs as a non-root user and serves FastAPI on port 8000. Configure `DATABASE_URL`, `APP_ENV` and `CORS_ORIGINS` through the hosting platform's secret/environment settings. Never bake credentials into the image or commit an environment file.

## Deployment sequence

1. Provision managed PostgreSQL with TLS and automated backups/PITR.
2. Configure a private durable object-storage bucket and implement/test its adapter. The current local archive explicitly refuses production mode.
3. Configure secrets in the hosting provider; do not paste secrets into GitHub or chat.
4. Run `alembic upgrade head` as a one-off/pre-deploy migration step after taking a backup.
5. Deploy the API container and configure the platform health check to `/health`; use `/readyz` for database readiness.
6. Restrict CORS to the actual frontend origin and verify logs/alerts.
7. Keep ingestion and schedulers disabled until object storage, provider permissions, reconciliation and operational controls are approved.

This container definition does not provision infrastructure, create a database, configure object storage, or enable live ingestion. The API must not be considered production-ready until those dependencies are in place.
