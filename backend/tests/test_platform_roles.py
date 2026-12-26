from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app import auth
from app.db import Base
from app.models import PlatformRoleEvent
from app.services.platform_roles import (
    PlatformRoleConflict,
    count_active_platform_admins,
    get_platform_role_history,
    record_platform_role_change,
)

ADMIN_ID = UUID("b5d8b7d8-13b5-4f0e-8b57-c61b83f6d2ad")
TARGET_ID = UUID("7b9d5b8e-7f6a-4f2a-9c1d-7e2a1e0c4f33")


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://")
    PlatformRoleEvent.__table__.create(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with factory() as db:
        yield db
    engine.dispose()


def add_role(db, user_id, role="platform_admin", event="granted", key="seed"):
    db.add(
        PlatformRoleEvent(
            target_user_id=user_id,
            role_code=role,
            event_type=event,
            actor_type="service",
            actor_subject="test-bootstrap",
            reason="test fixture platform role assignment",
            idempotency_key=key,
        )
    )
    db.commit()


def change(db, *, target=TARGET_ID, role="researcher", action="grant", key="role-change-0001"):
    return record_platform_role_change(
        db,
        target_user_id=str(target),
        role_code=role,
        action=action,
        actor_user_id=str(ADMIN_ID),
        reason="Approved after identity and access review.",
        idempotency_key=key,
    )


def test_grant_and_revoke_are_append_only_role_events(db_session):
    add_role(db_session, ADMIN_ID)
    granted = change(db_session)
    db_session.commit()
    assert granted["action"] == "grant"

    revoked = change(db_session, role="researcher", action="revoke", key="role-change-0002")
    db_session.commit()

    events = db_session.scalars(
        select(PlatformRoleEvent).where(PlatformRoleEvent.target_user_id == TARGET_ID)
        .order_by(PlatformRoleEvent.id)
    ).all()
    assert [event.event_type for event in events] == ["granted", "revoked"]


def test_role_change_is_idempotent_and_rejects_key_reuse(db_session):
    add_role(db_session, ADMIN_ID)
    first = change(db_session)
    db_session.commit()
    replay = change(db_session)

    assert replay["idempotent_replay"] is True
    assert replay["event_id"] == first["event_id"]
    assert db_session.query(PlatformRoleEvent).count() == 2

    with pytest.raises(PlatformRoleConflict):
        record_platform_role_change(
            db_session,
            target_user_id=str(uuid4()),
            role_code="advisor",
            action="grant",
            actor_user_id=str(ADMIN_ID),
            reason="Different target and role should not reuse the same key.",
            idempotency_key="role-change-0001",
        )


def test_duplicate_grant_and_unassigned_revoke_are_rejected(db_session):
    add_role(db_session, ADMIN_ID)
    change(db_session)
    db_session.commit()
    with pytest.raises(PlatformRoleConflict):
        change(db_session, key="role-change-0002")
    with pytest.raises(PlatformRoleConflict):
        change(db_session, target=uuid4(), role="advisor", action="revoke", key="role-change-0003")


def test_final_platform_admin_cannot_be_revoked(db_session):
    add_role(db_session, ADMIN_ID)
    assert count_active_platform_admins(db_session) == 1
    with pytest.raises(PlatformRoleConflict):
        change(db_session, target=ADMIN_ID, role="platform_admin", action="revoke", key="role-change-0004")


def test_admin_can_be_revoked_when_another_admin_remains(db_session):
    add_role(db_session, ADMIN_ID)
    add_role(db_session, TARGET_ID, key="second-admin")
    result = change(
        db_session,
        target=ADMIN_ID,
        role="platform_admin",
        action="revoke",
        key="role-change-0005",
    )
    db_session.commit()
    assert result["action"] == "revoke"
    assert count_active_platform_admins(db_session) == 1


def test_invalid_role_is_rejected(db_session):
    with pytest.raises(ValueError):
        record_platform_role_change(
            db_session,
            target_user_id=str(TARGET_ID),
            role_code="root",
            action="grant",
            actor_user_id=str(ADMIN_ID),
            reason="This role is not part of the platform role set.",
            idempotency_key="role-change-0006",
        )


def test_supabase_admin_lookup_uses_server_key_and_requires_confirmed_identity(monkeypatch):
    monkeypatch.setattr(auth.settings, "supabase_url", "https://project.supabase.co")
    monkeypatch.setattr(auth.settings, "supabase_service_role_key", "sb_secret_server_only")
    captured = {}

    class Response:
        status_code = 200
        def json(self):
            return {"user": {
                "id": str(TARGET_ID),
                "email": "verified@example.com",
                "email_confirmed_at": "2026-12-26T10:00:00Z",
                "is_anonymous": False,
            }}

    def fake_get(url, *, headers, timeout):
        captured["url"] = url
        captured["headers"] = headers
        return Response()

    monkeypatch.setattr(auth.httpx, "get", fake_get)
    user = auth.get_supabase_user_for_role_assignment(str(TARGET_ID))
    assert user == {"id": str(TARGET_ID), "email": "verified@example.com"}
    assert captured["headers"]["apikey"] == "sb_secret_server_only"
    assert "Authorization" not in captured["headers"]


def test_supabase_admin_lookup_rejects_anonymous_user(monkeypatch):
    monkeypatch.setattr(auth.settings, "supabase_url", "https://project.supabase.co")
    monkeypatch.setattr(auth.settings, "supabase_service_role_key", "service-role-jwt")

    class Response:
        status_code = 200
        def json(self):
            return {"user": {"id": str(TARGET_ID), "is_anonymous": True}}

    monkeypatch.setattr(auth.httpx, "get", lambda *args, **kwargs: Response())
    with pytest.raises(auth.SupabaseUserNotEligible):
        auth.get_supabase_user_for_role_assignment(str(TARGET_ID))



def test_revoked_actor_cannot_change_roles(db_session):
    add_role(db_session, ADMIN_ID)
    db_session.add(
        PlatformRoleEvent(
            target_user_id=ADMIN_ID,
            role_code="platform_admin",
            event_type="revoked",
            actor_type="service",
            actor_subject="security-test",
            reason="The administrator role was revoked before this operation.",
            idempotency_key="admin-revoke-before-action",
        )
    )
    db_session.commit()

    with pytest.raises(PlatformRoleConflict):
        change(db_session, key="role-change-after-admin-revocation")


def test_role_history_returns_active_roles_and_recent_events(db_session):
    add_role(db_session, ADMIN_ID)
    change(db_session)
    db_session.commit()
    history = get_platform_role_history(db_session, str(TARGET_ID))

    assert history["target_user_id"] == str(TARGET_ID)
    assert history["roles"] == ["researcher"]
    assert len(history["events"]) == 1
    assert history["events"][0]["event_type"] == "granted"
    assert history["events"][0]["reason"] == "Approved after identity and access review."
