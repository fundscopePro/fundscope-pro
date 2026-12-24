from hashlib import sha256

import httpx
import pytest

from app.providers.supabase_archive import ArchiveError, SupabaseStorageArchive


def make_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def make_store(client):
    return SupabaseStorageArchive(
        supabase_url="https://project.supabase.co",
        service_role_key="server-secret",
        bucket="raw-provider-archives",
        client=client,
    )


def test_bucket_check_uses_authenticated_read_only_request():
    seen = {}

    def handler(request):
        seen["method"] = request.method
        seen["url"] = str(request.url)
        seen["auth"] = request.headers.get("authorization")
        seen["apikey"] = request.headers.get("apikey")
        return httpx.Response(200, json={"id": "raw-provider-archives", "public": False})

    client = make_client(handler)
    store = make_store(client)
    assert store.check_bucket() is True
    assert seen["method"] == "GET"
    assert seen["url"].endswith("/storage/v1/bucket/raw-provider-archives")
    assert seen["auth"] == "Bearer server-secret"
    assert seen["apikey"] == "server-secret"
    client.close()


def test_bucket_check_fails_without_leaking_credentials():
    client = make_client(lambda request: httpx.Response(403, json={"message": "Forbidden"}))
    store = make_store(client)
    with pytest.raises(ArchiveError, match="connectivity check failed"):
        store.check_bucket()
    client.close()


def test_uploads_exact_bytes_to_private_content_addressed_object():
    payload = b"official AMFI bytes\n"
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = request.read()
        seen["auth"] = request.headers.get("authorization")
        seen["apikey"] = request.headers.get("apikey")
        return httpx.Response(200, json={"Key": "stored"})

    client = make_client(handler)
    store = make_store(client)
    result = store.archive("AMFI_MF", "nav", payload)

    assert result.content_sha256 == sha256(payload).hexdigest()
    assert result.byte_size == len(payload)
    assert result.storage_key == f"amfi_mf/nav/{sha256(payload).hexdigest()}.raw"
    assert seen["body"] == payload
    assert seen["auth"] == "Bearer server-secret"
    assert seen["apikey"] == "server-secret"
    assert "/storage/v1/object/raw-provider-archives/" in seen["url"]
    client.close()


def test_conflict_is_idempotent_only_when_existing_bytes_match():
    payload = b"same content"

    def handler(request):
        if request.method == "POST":
            return httpx.Response(409, json={"message": "already exists"})
        return httpx.Response(200, content=payload)

    client = make_client(handler)
    store = make_store(client)
    result = store.archive("AMFI_SIF", "nav", payload)
    assert result.content_sha256 == sha256(payload).hexdigest()
    client.close()


def test_conflict_with_different_existing_bytes_fails_integrity_check():
    def handler(request):
        if request.method == "POST":
            return httpx.Response(409)
        return httpx.Response(200, content=b"tampered")

    client = make_client(handler)
    store = make_store(client)
    with pytest.raises(ArchiveError, match="integrity"):
        store.archive("AMFI_MF", "nav", b"expected")
    client.close()


@pytest.mark.parametrize("kwargs", [
    {"supabase_url": "http://project.supabase.co", "service_role_key": "x", "bucket": "raw"},
    {"supabase_url": "https://project.supabase.co", "service_role_key": "", "bucket": "raw"},
    {"supabase_url": "https://project.supabase.co", "service_role_key": "x", "bucket": "../bad"},
])
def test_rejects_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        SupabaseStorageArchive(**kwargs)


def test_rejects_empty_payload():
    client = make_client(lambda request: httpx.Response(200))
    store = make_store(client)
    with pytest.raises(ArchiveError, match="empty"):
        store.archive("AMFI_MF", "nav", b"")
    client.close()


def test_legacy_http_400_duplicate_response_is_verified_by_readback():
    payload = b"already archived"

    def handler(request):
        if request.method == "POST":
            return httpx.Response(400, json={
                "statusCode": "409",
                "error": "Duplicate",
                "message": "The resource already exists",
            })
        return httpx.Response(200, content=payload)

    client = make_client(handler)
    store = SupabaseStorageArchive(
        supabase_url="https://project.supabase.co",
        service_role_key="server-secret",
        bucket="raw-provider-archives",
        client=client,
    )
    result = store.archive("AMFI_MF", "nav", payload)
    assert result.content_sha256 == sha256(payload).hexdigest()
    client.close()
