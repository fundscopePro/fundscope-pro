from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from hashlib import sha256

import pytest

from app.db import Base
from app.models import RawSourceArchive
from app.providers.raw_archive import ArchivedPayload, LocalRawArchive
from app.services.raw_source_archival import archive_source_payload


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return Session(engine)


def test_archive_payload_registers_metadata_before_caller_commit(tmp_path):
    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        row, created = archive_source_payload(
            db, store, provider_code="AMFI_MF", dataset="nav",
            source_url="https://portal.amfiindia.com/spages/NAVAll.txt",
            payload=b"official payload", parser_version="amfi-v1",
        )
        assert created is True
        assert row.content_sha256
        assert row.byte_size == len(b"official payload")
        db.commit()
        assert db.scalar(select(RawSourceArchive).where(RawSourceArchive.id == row.id))


def test_same_payload_reuses_existing_metadata(tmp_path):
    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        args = dict(
            provider_code="AMFI_MF", dataset="nav",
            source_url="https://portal.amfiindia.com/spages/NAVAll.txt",
            payload=b"same official payload", parser_version="amfi-v1",
        )
        first, created_first = archive_source_payload(db, store, **args)
        second, created_second = archive_source_payload(db, store, **args)
        assert created_first is True
        assert created_second is False
        assert first.id == second.id
        assert db.query(RawSourceArchive).count() == 1



@pytest.mark.parametrize(
    "archive_result, message",
    [
        (
            ArchivedPayload("AMFI_MF/nav/wrong.raw", "0" * 64, len(b"official payload")),
            "content hash",
        ),
        (
            ArchivedPayload("AMFI_MF/nav/wrong-size.raw", sha256(b"official payload").hexdigest(), 1),
            "byte size",
        ),
        (
            ArchivedPayload("", sha256(b"official payload").hexdigest(), len(b"official payload")),
            "empty storage key",
        ),
    ],
)
def test_rejects_archive_adapter_integrity_mismatch(archive_result, message):
    class MisreportingArchive:
        def archive(self, provider_code, dataset, payload):
            return archive_result

    with make_session() as db:
        with pytest.raises(RuntimeError, match=message):
            archive_source_payload(
                db, MisreportingArchive(), provider_code="AMFI_MF", dataset="nav",
                source_url="https://portal.amfiindia.com/spages/NAVAll.txt",
                payload=b"official payload", parser_version="amfi-v1",
            )
        assert db.query(RawSourceArchive).count() == 0
