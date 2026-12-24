"""Select the correct raw archive backend for the current environment."""
from __future__ import annotations

from app.providers.raw_archive import LocalRawArchive
from app.providers.supabase_archive import SupabaseStorageArchive


def build_raw_archive(settings):
    """Build an archive adapter without performing network or storage writes.

    Production is fail-closed: it cannot fall back to ephemeral local disk.
    """
    if settings.app_env.lower() == "production":
        if not settings.supabase_url or not settings.supabase_service_role_key:
            raise RuntimeError(
                "Production raw archive requires SUPABASE_URL and "
                "SUPABASE_SERVICE_ROLE_KEY."
            )
        return SupabaseStorageArchive(
            supabase_url=settings.supabase_url,
            service_role_key=settings.supabase_service_role_key,
            bucket=settings.raw_archive_bucket,
        )

    return LocalRawArchive(settings.raw_archive_dir, app_env=settings.app_env)
