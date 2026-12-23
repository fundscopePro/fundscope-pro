# Render free bootstrap

The API Blueprint explicitly selects Render's `free` web-service compute plan so the initial service can be created without enabling paid instances.

This is for deployment smoke tests and integration validation only, not production operation:
- Free web services spin down after 15 minutes without inbound traffic and can take about a minute to wake.
- The filesystem is ephemeral; do not store raw provider archives or durable state on the service filesystem.
- Free services have resource and usage limits and are not suitable for production reliability.
- Keep ingestion disabled. Configure durable object storage before any production ingestion.
- Upgrade to a suitable paid compute plan only after reviewing costs and production requirements.

The Blueprint does not provision a database, create secrets, or run migrations automatically.
