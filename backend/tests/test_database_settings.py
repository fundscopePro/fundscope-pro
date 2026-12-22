from pydantic import ValidationError
import pytest

from app.db import Settings


def test_supabase_postgresql_uri_uses_psycopg_v3():
    settings = Settings(
        database_url="postgresql://postgres.example:secret@pooler.example:5432/postgres",
        app_env="production",
    )
    assert settings.database_url.startswith("postgresql+psycopg://")


def test_production_rejects_sqlite():
    with pytest.raises(ValidationError):
        Settings(database_url="sqlite:///./test.db", app_env="production")


def test_development_keeps_sqlite():
    settings = Settings(database_url="sqlite:///./test.db", app_env="development")
    assert settings.database_url == "sqlite:///./test.db"
