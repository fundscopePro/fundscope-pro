from uuid import UUID

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import authorization
from app.db import Base
from app.models import PlatformRoleEvent

USER_ID = UUID("b5d8b7d8-13b5-4f0e-8b57-c61b83f6d2ad")


@pytest.fixture
def role_session_factory():
    engine = create_engine("sqlite://")
    PlatformRoleEvent.__table__.create(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    yield factory
    engine.dispose()


def add_event(db, *, role, event, event_id, reason="approved by platform owner"):
    db.add(
        PlatformRoleEvent(
            target_user_id=USER_ID,
            role_code=role,
            event_type=event,
            actor_type="user",
            actor_subject="platform-owner-subject",
            reason=reason,
            idempotency_key=event_id,
        )
    )
    db.commit()


def test_active_roles_use_latest_event_per_user_and_role(role_session_factory):
    with role_session_factory() as db:
        add_event(db, role="advisor", event="granted", event_id="advisor-grant-1")
        add_event(db, role="researcher", event="granted", event_id="research-grant-1")
        add_event(db, role="advisor", event="revoked", event_id="advisor-revoke-1")

        assert authorization.get_active_platform_roles(db, USER_ID) == ["researcher"]


def test_role_lookup_returns_no_roles_for_invalid_identity(role_session_factory):
    with role_session_factory() as db:
        assert authorization.get_active_platform_roles(db, "not-a-uuid") == []


def test_role_guard_rejects_user_without_required_role(role_session_factory, monkeypatch):
    monkeypatch.setattr(authorization, "SessionLocal", role_session_factory)
    guard = authorization.require_platform_roles("data_steward")

    with pytest.raises(HTTPException) as exc:
        guard({"id": str(USER_ID), "email": "user@example.com"})

    assert exc.value.status_code == 403


def test_role_guard_accepts_only_server_assigned_role(role_session_factory, monkeypatch):
    monkeypatch.setattr(authorization, "SessionLocal", role_session_factory)
    with role_session_factory() as db:
        add_event(db, role="data_steward", event="granted", event_id="steward-grant-1")

    guard = authorization.require_platform_roles("data_steward")
    result = guard({"id": str(USER_ID), "email": "user@example.com"})
    assert result["roles"] == ["data_steward"]


def test_unknown_role_cannot_be_required():
    with pytest.raises(ValueError):
        authorization.require_platform_roles("superuser")



def test_any_role_guard_accepts_one_of_the_allowed_roles(role_session_factory, monkeypatch):
    monkeypatch.setattr(authorization, "SessionLocal", role_session_factory)
    with role_session_factory() as db:
        add_event(db, role="platform_admin", event="granted", event_id="platform-admin-grant-1")

    guard = authorization.require_any_platform_role("data_steward", "platform_admin")
    result = guard({"id": str(USER_ID), "email": "user@example.com"})
    assert result["roles"] == ["platform_admin"]


def test_any_role_guard_rejects_user_without_any_allowed_role(role_session_factory, monkeypatch):
    monkeypatch.setattr(authorization, "SessionLocal", role_session_factory)
    guard = authorization.require_any_platform_role("data_steward", "platform_admin")

    with pytest.raises(HTTPException) as exc:
        guard({"id": str(USER_ID), "email": "user@example.com"})

    assert exc.value.status_code == 403
