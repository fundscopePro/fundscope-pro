from __future__ import annotations

from typing import Protocol


class ArchiveReceipt(Protocol):
    storage_key: str
    content_sha256: str
    byte_size: int


class RawArchiveStore(Protocol):
    """Structural contract shared by local and durable raw archive adapters."""

    def archive(self, provider_code: str, dataset: str, payload: bytes) -> ArchiveReceipt:
        ...
