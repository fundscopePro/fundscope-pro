import httpx
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app import auth


VALID_USER_ID = "b5d8b7d8-13b5-4f0e-8b57-c61b83f6d2ad"


class FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def bearer(token="signed-user-token"):
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


def configure_auth(monkeypatch):
    monkeypatch.setattr(auth.settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(auth.settings, "supabase_service_role_key", "server-only-key")


def test_current_user_uses_auth_server_and_returns_only_minimal_identity(monkeypatch):
    configure_auth(monkeypatch)
    captured = {}

    def fake_get(url, *, headers, timeout):
        captured.update(url=url, headers=headers, timeout=timeout)
        return FakeResponse(200, {
            "id": VALID_USER_ID,
            "email": "investor@example.com",
            "user_metadata": {"role": "admin"},
            "app_metadata": {"role": "owner"},
            "is_anonymous": False,
        })

    monkeypatch.setattr(auth.httpx, "get", fake_get)

    user = auth.get_current_user(bearer())

    assert user == {"id": VALID_USER_ID, "email": "investor@example.com"}
    assert captured["url"] == "https://example.supabase.co/auth/v1/user"
    assert captured["headers"]["apikey"] == "server-only-key"
    assert captured["headers"]["Authorization"] == "Bearer signed-user-token"
    assert captured["timeout"] == auth._AUTH_TIMEOUT_SECONDS


def test_missing_bearer_token_is_rejected(monkeypatch):
    configure_auth(monkeypatch)
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(None)
    assert exc.value.status_code == 401
    assert exc.value.headers["WWW-Authenticate"] == "Bearer"


def test_invalid_or_expired_token_is_rejected(monkeypatch):
    configure_auth(monkeypatch)
    monkeypatch.setattr(auth.httpx, "get", lambda *args, **kwargs: FakeResponse(401, {}))
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(bearer())
    assert exc.value.status_code == 401


def test_auth_upstream_failure_returns_service_unavailable(monkeypatch):
    configure_auth(monkeypatch)

    def fail(*args, **kwargs):
        raise httpx.TimeoutException("private upstream details")

    monkeypatch.setattr(auth.httpx, "get", fail)
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(bearer())
    assert exc.value.status_code == 503
    assert "private upstream details" not in exc.value.detail


def test_missing_server_auth_configuration_returns_service_unavailable(monkeypatch):
    monkeypatch.setattr(auth.settings, "supabase_url", None)
    monkeypatch.setattr(auth.settings, "supabase_service_role_key", None)
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(bearer())
    assert exc.value.status_code == 503


def test_anonymous_supabase_sessions_are_not_accepted_for_account_features(monkeypatch):
    configure_auth(monkeypatch)
    monkeypatch.setattr(
        auth.httpx,
        "get",
        lambda *args, **kwargs: FakeResponse(
            200, {"id": VALID_USER_ID, "email": None, "is_anonymous": True}
        ),
    )
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(bearer())
    assert exc.value.status_code == 403


def test_malformed_user_identity_is_rejected(monkeypatch):
    configure_auth(monkeypatch)
    monkeypatch.setattr(
        auth.httpx,
        "get",
        lambda *args, **kwargs: FakeResponse(200, {"id": "not-a-uuid"}),
    )
    with pytest.raises(HTTPException) as exc:
        auth.get_current_user(bearer())
    assert exc.value.status_code == 401
