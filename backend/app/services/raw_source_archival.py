"""Persist raw provider payloads before any parsing or NAV writes."""
from __future__ import annotations

from datetime import datetime
from hashlib import sha256
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import RawSourceArchive, utc_now
from app.providers.raw_archive import RawArchiveStore


def archive_source_payload(
    db: Session,
    archive_store: RawArchiveStore,
    *,
    provider_code: str,
    dataset: str,
    source_url: str,
    payload: bytes,
    parser_version: str,
    retrieved_at: datetime | None = None,
) -> tuple[RawSourceArchive, bool]:
    """Archive exact bytes and register metadata; caller owns the DB transaction.

    Returns (metadata_row, created). Repeated payloads for a provider reuse the
    existing metadata row. Objects may remain orphaned if the DB transaction later
    rolls back; retries are safe because storage is content-addressed.
    """
    archived = archive_store.archive(provider_code, dataset, payload)
    expected_digest = sha256(payload).hexdigest()
    if archived.content_sha256 != expected_digest:
        raise RuntimeError("Archive adapter returned a content hash that does not match the source payload")
    if archived.byte_size != len(payload):
        raise RuntimeError("Archive adapter returned a byte size that does not match the source payload")
    if not archived.storage_key:
        raise RuntimeError("Archive adapter returned an empty storage key")

    existing = db.scalar(
        select(RawSourceArchive).where(
            RawSourceArchive.provider_code == provider_code,
            RawSourceArchive.content_sha256 == archived.content_sha256,
        )
    )
    if existing is not None:
        if existing.storage_key != archived.storage_key:
            raise RuntimeError("Archive metadata integrity mismatch for identical payload")
        return existing, False

    row = RawSourceArchive(
        provider_code=provider_code,
        dataset=dataset,
        source_url=source_url,
        retrieved_at=retrieved_at or utc_now(),
        content_sha256=archived.content_sha256,
        byte_size=archived.byte_size,
        storage_key=archived.storage_key,
        parser_version=parser_version,
    )
    db.add(row)
    db.flush()
    return row, True
