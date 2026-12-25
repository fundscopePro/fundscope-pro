from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from app.db import settings


def test_nav_archive_migration_backfills_legacy_storage_key_references(tmp_path, monkeypatch):
    backend_dir = Path(__file__).resolve().parents[1]
    database_path = tmp_path / "migration-backfill.sqlite"
    database_url = f"sqlite:///{database_path}"
    monkeypatch.setattr(settings, "database_url", database_url)

    config = Config(str(backend_dir / "alembic.ini"))
    config.set_main_option("script_location", str(backend_dir / "migrations"))

    # Build the exact pre-0007 schema, then insert legacy observations that
    # only know the archive through raw_payload_ref.
    command.upgrade(config, "0006_ingestion_quality_audit")

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO providers (code, name, authority, terms_url, enabled) "
            "VALUES ('AMFI_MF', 'AMFI Mutual Fund NAV', 'primary', NULL, 1)"
        ))
        provider_id = connection.execute(
            text("SELECT id FROM providers WHERE code = 'AMFI_MF'")
        ).scalar_one()

        connection.execute(text(
            "INSERT INTO fund_schemes "
            "(provider_id, provider_scheme_code, canonical_id, name, fund_type, plan, option, category, active) "
            "VALUES (:provider_id, '100001', NULL, 'Migration Test Scheme', "
            "'mutual_fund', 'Direct Plan', 'Growth', 'Equity', 1)"
        ), {"provider_id": provider_id})
        scheme_id = connection.execute(
            text("SELECT id FROM fund_schemes WHERE provider_scheme_code = '100001'")
        ).scalar_one()

        storage_key = "amfi_mf/nav/migration-test.raw"
        connection.execute(text(
            "INSERT INTO raw_source_archives "
            "(provider_code, dataset, source_url, retrieved_at, content_sha256, byte_size, storage_key, parser_version) "
            "VALUES ('AMFI_MF', 'nav', 'https://portal.amfiindia.com/spages/NAVAll.txt', "
            "'2026-12-25 12:00:00', :digest, 128, :storage_key, 'legacy-test')"
        ), {"digest": "b" * 64, "storage_key": storage_key})
        archive_id = connection.execute(
            text("SELECT id FROM raw_source_archives WHERE storage_key = :storage_key"),
            {"storage_key": storage_key},
        ).scalar_one()

        base_values = {
            "scheme_id": scheme_id,
            "provider_id": provider_id,
            "nav": "12.345600",
            "currency": "INR",
            "source_url": "https://portal.amfiindia.com/spages/NAVAll.txt",
            "retrieved_at": "2026-12-25 12:01:00",
            "published_at": None,
            "raw_value": "12.3456",
            "parser_version": "legacy-test",
            "quality_state": "unverified",
            "quality_reason": "Legacy observation",
        }
        connection.execute(text(
            "INSERT INTO nav_observations "
            "(scheme_id, provider_id, effective_date, nav, currency, source_url, retrieved_at, "
            "published_at, raw_payload_ref, raw_value, parser_version, quality_state, quality_reason) "
            "VALUES (:scheme_id, :provider_id, '2026-12-24', :nav, :currency, :source_url, "
            ":retrieved_at, :published_at, :storage_key, :raw_value, :parser_version, "
            ":quality_state, :quality_reason)"
        ), {**base_values, "storage_key": storage_key})
        connection.execute(text(
            "INSERT INTO nav_observations "
            "(scheme_id, provider_id, effective_date, nav, currency, source_url, retrieved_at, "
            "published_at, raw_payload_ref, raw_value, parser_version, quality_state, quality_reason) "
            "VALUES (:scheme_id, :provider_id, '2026-12-23', :nav, :currency, :source_url, "
            ":retrieved_at, :published_at, 'legacy/unmatched-key', :raw_value, :parser_version, "
            ":quality_state, :quality_reason)"
        ), base_values)

    command.upgrade(config, "head")
    with engine.connect() as connection:
        linked_id = connection.execute(text(
            "SELECT raw_source_archive_id FROM nav_observations WHERE effective_date = '2026-12-24'"
        )).scalar_one()
        unlinked_id = connection.execute(text(
            "SELECT raw_source_archive_id FROM nav_observations WHERE effective_date = '2026-12-23'"
        )).scalar_one()

    assert linked_id == archive_id
    assert unlinked_id is None
    engine.dispose()
