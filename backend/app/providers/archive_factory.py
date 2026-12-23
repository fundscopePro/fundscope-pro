"""Build the configured production archive adapter from backend-only env vars."""
from __future__ import annotations

import os

from app.providers.raw_archive import ArchiveError
from app.providers.supabase_archive import SupabaseStorageArchive


def create_production_archive_store() -> SupabaseStorageArchive:
    app_env = os.getenv("APP_ENV", "development").lower()
    if app_env != "production":
        raise ArchiveError("This factory is reserved for production ingestion workflows")

    supabase_url = os.getenv("SUPABASE_URL", "").strip()
    service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    bucket = os.getenv("RAW_ARCHIVE_BUCKET", "raw-provider-archives").strip()

    missing = [
        name for name, value in (
            ("SUPABASE_URL", supabase_url),
            ("SUPABASE_SERVICE_ROLE_KEY", service_role_key),
            ("RAW_ARCHIVE_BUCKET", bucket),
        ) if not value
    ]
    if missing:
        raise ArchiveError("Missing required production archive configuration: " + ", ".join(missing))

    return SupabaseStorageArchive(
        supabase_url=supabase_url,
        service_role_key=service_role_key,
        bucket=bucket,
    )
