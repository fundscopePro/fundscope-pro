from hashlib import sha256

import pytest

from app.providers.raw_archive import ArchiveError, LocalRawArchive


def test_archives_exact_bytes_and_returns_integrity_metadata(tmp_path):
    payload = b"official source bytes\n"
    archive = LocalRawArchive(tmp_path)
    result = archive.archive("AMFI_MF", "nav", payload)

    assert result.content_sha256 == sha256(payload).hexdigest()
    assert result.byte_size == len(payload)
    assert (tmp_path / result.storage_key).read_bytes() == payload


def test_repeated_archive_is_idempotent(tmp_path):
    payload = b"same official response"
    archive = LocalRawArchive(tmp_path)
    first = archive.archive("AMFI_MF", "nav", payload)
    second = archive.archive("AMFI_MF", "nav", payload)

    assert first == second
    assert len(list(tmp_path.rglob("*.raw"))) == 1


def test_rejects_empty_payload_and_invalid_provider(tmp_path):
    archive = LocalRawArchive(tmp_path)
    with pytest.raises(ArchiveError):
        archive.archive("AMFI_MF", "nav", b"")
    with pytest.raises(ValueError):
        archive.archive("../bad", "nav", b"payload")


def test_local_archive_is_blocked_in_production(tmp_path):
    with pytest.raises(ArchiveError, match="durable object storage"):
        LocalRawArchive(tmp_path, app_env="production")
