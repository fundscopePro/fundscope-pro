"""Raw provider payload archival with integrity checks.

The filesystem backend is for local development only. Production must use
durable object storage before ingestion is enabled.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Protocol
import os
import re


class ArchiveError(RuntimeError):
    """Raised when a raw provider payload cannot be safely archived."""


@dataclass(frozen=True)
class ArchivedPayload:
    storage_key: str
    content_sha256: str
    byte_size: int


class RawArchiveStore(Protocol):
    """Structural interface shared by local and durable archive adapters."""

    def archive(self, provider_code: str, dataset: str, payload: bytes) -> ArchivedPayload:
        ...


class LocalRawArchive:
    """Write immutable payloads under a configured local directory."""

    def __init__(self, root: str | Path, *, app_env: str = "development"):
        if app_env.lower() == "production":
            raise ArchiveError(
                "Local raw archive is disabled in production; configure durable object storage."
            )
        self.root = Path(root).expanduser().resolve()

    def archive(self, provider_code: str, dataset: str, payload: bytes) -> ArchivedPayload:
        if not re.fullmatch(r"[A-Z0-9_-]{2,40}", provider_code):
            raise ValueError("Invalid provider code")
        if not re.fullmatch(r"[a-z0-9_-]{2,80}", dataset):
            raise ValueError("Invalid dataset name")
        if not payload:
            raise ArchiveError("Refusing to archive an empty provider response")

        digest = sha256(payload).hexdigest()
        relative = Path(provider_code.lower()) / dataset / f"{digest}.raw"
        target = (self.root / relative).resolve()
        if self.root not in target.parents:
            raise ArchiveError("Archive path escaped configured root")
        target.parent.mkdir(parents=True, exist_ok=True)

        if target.exists():
            existing = target.read_bytes()
            if sha256(existing).hexdigest() != digest:
                raise ArchiveError("Existing archive object failed its integrity check")
        else:
            temporary = target.with_name(target.name + f".{os.getpid()}.tmp")
            try:
                with temporary.open("xb") as handle:
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temporary, target)
            finally:
                if temporary.exists():
                    temporary.unlink()

        return ArchivedPayload(
            storage_key=relative.as_posix(),
            content_sha256=digest,
            byte_size=len(payload),
        )
