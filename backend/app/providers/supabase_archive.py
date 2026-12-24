"""Durable raw-payload storage using Supabase Storage's authenticated API.

Objects are content-addressed and immutable. The service-role key must remain
server-side and must never be exposed to the frontend.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import re
from urllib.parse import quote

import httpx


class ArchiveError(RuntimeError):
    """Raised when durable raw payload storage cannot be verified."""


@dataclass(frozen=True)
class ArchivedPayload:
    storage_key: str
    content_sha256: str
    byte_size: int


class SupabaseStorageArchive:
    """Archive exact provider bytes in a private Supabase Storage bucket."""

    def __init__(
        self,
        *,
        supabase_url: str,
        service_role_key: str,
        bucket: str,
        client: httpx.Client | None = None,
        timeout_seconds: float = 10.0,
    ):
        if not supabase_url.startswith("https://"):
            raise ValueError("Supabase project URL must use HTTPS")
        if not service_role_key.strip():
            raise ValueError("Supabase service-role key is required")
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,62}", bucket):
            raise ValueError("Invalid Supabase Storage bucket name")
        self.base_url = supabase_url.rstrip("/")
        self.service_role_key = service_role_key
        self.bucket = bucket
        self._client = client or httpx.Client(timeout=timeout_seconds)
        self._owns_client = client is None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def check_bucket(self) -> bool:
        """Verify authenticated access to the configured bucket without writing."""
        url = f"{self.base_url}/storage/v1/bucket/{quote(self.bucket, safe='')}"
        headers = {
            "apikey": self.service_role_key,
            "Authorization": f"Bearer {self.service_role_key}",
        }
        try:
            response = self._client.get(url, headers=headers)
            response.raise_for_status()
            return True
        except httpx.HTTPError as exc:
            raise ArchiveError(
                f"Supabase Storage bucket connectivity check failed: {exc}"
            ) from exc

    def archive(self, provider_code: str, dataset: str, payload: bytes) -> ArchivedPayload:
        if not re.fullmatch(r"[A-Z0-9_-]{2,40}", provider_code):
            raise ValueError("Invalid provider code")
        if not re.fullmatch(r"[a-z0-9_-]{2,80}", dataset):
            raise ValueError("Invalid dataset name")
        if not payload:
            raise ArchiveError("Refusing to archive an empty provider response")

        digest = sha256(payload).hexdigest()
        storage_key = f"{provider_code.lower()}/{dataset}/{digest}.raw"
        encoded_key = "/".join(quote(part, safe="") for part in storage_key.split("/"))
        url = f"{self.base_url}/storage/v1/object/{quote(self.bucket, safe='')}/{encoded_key}"
        headers = {
            "apikey": self.service_role_key,
            "Authorization": f"Bearer {self.service_role_key}",
            "Content-Type": "application/octet-stream",
            "Cache-Control": "private, max-age=0",
            "x-upsert": "false",
        }

        try:
            response = self._client.post(url, content=payload, headers=headers)
            if response.status_code in (200, 201):
                return ArchivedPayload(storage_key, digest, len(payload))

            # A content-addressed object may already exist after a retry. Never
            # assume a conflict is safe: read it back and verify exact bytes.
            # Supabase standard uploads may report an existing object as HTTP
            # 400 with statusCode "409" (legacy API), or HTTP 409 (new API).
            duplicate = response.status_code == 409
            if response.status_code == 400:
                try:
                    body = response.json()
                    duplicate = str(body.get("statusCode", "")) == "409" or body.get("error") in {
                        "Duplicate", "KeyAlreadyExists"
                    } or body.get("code") == "KeyAlreadyExists"
                except (ValueError, AttributeError):
                    duplicate = False
            if duplicate:
                existing = self._client.get(
                    url,
                    headers={
                        "apikey": self.service_role_key,
                        "Authorization": f"Bearer {self.service_role_key}",
                    },
                )
                existing.raise_for_status()
                if sha256(existing.content).hexdigest() != digest or existing.content != payload:
                    raise ArchiveError("Existing Supabase archive object failed integrity verification")
                return ArchivedPayload(storage_key, digest, len(payload))

            response.raise_for_status()
            raise ArchiveError(f"Unexpected Supabase Storage response: {response.status_code}")
        except httpx.HTTPError as exc:
            raise ArchiveError(f"Could not persist or verify raw payload in Supabase Storage: {exc}") from exc

    def __enter__(self) -> "SupabaseStorageArchive":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
