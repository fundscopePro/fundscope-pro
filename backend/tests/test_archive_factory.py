from types import SimpleNamespace

import pytest

from app.providers.archive_factory import build_raw_archive
from app.providers.raw_archive import LocalRawArchive
from app.providers.supabase_archive import SupabaseStorageArchive


def test_development_uses_local_archive(tmp_path):
    settings = SimpleNamespace(
        app_env="development",
        raw_archive_dir=str(tmp_path),
        supabase_url=None,
        supabase_service_role_key=None,
        raw_archive_bucket="raw-provider-archives",
    )
    assert isinstance(build_raw_archive(settings), LocalRawArchive)


def test_production_uses_supabase_archive_without_network_write():
    settings = SimpleNamespace(
        app_env="production",
        raw_archive_dir="/tmp/should-not-be-used",
        supabase_url="https://project.supabase.co",
        supabase_service_role_key="server-only-secret",
        raw_archive_bucket="raw-provider-archives",
    )
    archive = build_raw_archive(settings)
    assert isinstance(archive, SupabaseStorageArchive)
    assert archive.bucket == "raw-provider-archives"
    archive.close()


def test_production_fails_closed_when_storage_credentials_missing():
    settings = SimpleNamespace(
        app_env="production",
        raw_archive_dir="/tmp/should-not-be-used",
        supabase_url="https://project.supabase.co",
        supabase_service_role_key=None,
        raw_archive_bucket="raw-provider-archives",
    )
    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        build_raw_archive(settings)
