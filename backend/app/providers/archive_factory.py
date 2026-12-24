"""Select the correct raw archive backend for the current environment."""
from __future__ import annotations

import os

from app.providers.raw_archive import ArchiveError, LocalRawArchive
from app.providers.supabase_archive import SupabaseStorageArchive


def build_raw_archive(settings):
    """Build an archive adapter without performing network or storage writes.

    Production is fail-closed: it cannot fall back to ephemeral local disk.
    """
    if settings.app_env.lower() == "production":
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise ArchiveError(
                "Production raw archive requires SUPABASE_URL and "
                "SUPABASE_SERVICE_ROLE_KEY."
            )
        return SupabaseStorageArchive(
            supabase_url=settings.supabase_url,
            service_role_key=settings.supabase_service_role_key,
            bucket=settings.raw_archive_bucket,
        )

    return LocalRawArchive(settings.raw_archive_dir, app_env=settings.app_env)


def create_production_archive_store() -> SupabaseStorageArchive:
    """Create the durable archive adapter for the explicitly invoked CLI workflow."""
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
        raise ArchiveError(
            "Missing required production archive configuration: " + ", ".join(missing)
        )

    return SupabaseStorageArchive(
        supabase_url=supabase_url,
        service_role_key=service_role_key,
        bucket=bucket,
    )
