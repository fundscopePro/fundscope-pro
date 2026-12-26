"""Audited platform-role grant/revoke operations."""

from __future__ import annotations

from hashlib import sha256
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.authorization import get_active_platform_roles
from app.models import PlatformRoleEvent

ROLE_CODES = frozenset({"advisor", "researcher", "data_steward", "platform_admin"})


class PlatformRoleConflict(Exception):
    pass


def _event_key(actor_id: str, request_key: str) -> str:
    return sha256(
        f"fundscope-role-change|{actor_id}|{request_key}".encode("utf-8")
    ).hexdigest()


def count_active_platform_admins(db: Session) -> int:
    events = db.scalars(
        select(PlatformRoleEvent)
        .where(PlatformRoleEvent.role_code == "platform_admin")
        .order_by(PlatformRoleEvent.id)
    ).all()
    latest: dict[UUID, str] = {}
    for event in events:
        latest[event.target_user_id] = event.event_type
    return sum(1 for event_type in latest.values() if event_type == "granted")


def record_platform_role_change(
    db: Session,
    *,
    target_user_id: str,
    role_code: str,
    action: str,
    actor_user_id: str,
    reason: str,
    idempotency_key: str,
) -> dict:
    """Append a role event; callers must authenticate a platform administrator."""
    try:
        target_id = UUID(str(target_user_id))
        actor_id = UUID(str(actor_user_id))
    except (ValueError, TypeError, AttributeError):
        raise PlatformRoleConflict("The target or actor identity is invalid.") from None
    if role_code not in ROLE_CODES or action not in {"grant", "revoke"}:
        raise ValueError("Unsupported role code or action.")
    normalized_reason = reason.strip()
    if len(normalized_reason) < 10:
        raise ValueError("A meaningful role-change reason of at least 10 characters is required.")

    # Serialize before the idempotency lookup so concurrent retries cannot
    # both observe a missing key and race into a duplicate insert.
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(741001, 1)"))

    if "platform_admin" not in get_active_platform_roles(db, actor_id):
        raise PlatformRoleConflict(
            "The acting user no longer has the platform_admin role."
        )

    event_key = _event_key(str(actor_id), idempotency_key)
    existing = db.scalar(
        select(PlatformRoleEvent).where(PlatformRoleEvent.idempotency_key == event_key)
    )
    expected_event_type = "granted" if action == "grant" else "revoked"
    if existing is not None:
        if (
            existing.target_user_id != target_id
            or existing.role_code != role_code
            or existing.event_type != expected_event_type
            or existing.actor_subject != str(actor_id)
            or existing.reason != normalized_reason
        ):
            raise PlatformRoleConflict(
                "This idempotency key was already used for a different role change."
            )
        return {
            "event_id": existing.id,
            "target_user_id": str(target_id),
            "role_code": role_code,
            "action": action,
            "idempotent_replay": True,
        }

    current_roles = get_active_platform_roles(db, target_id)
    if action == "grant" and role_code in current_roles:
        raise PlatformRoleConflict("The target user already has this platform role.")
    if action == "revoke" and role_code not in current_roles:
        raise PlatformRoleConflict("The target user does not currently have this platform role.")

    if action == "revoke" and role_code == "platform_admin":
        if count_active_platform_admins(db) <= 1:
            raise PlatformRoleConflict(
                "The final platform administrator cannot be revoked."
            )

    event = PlatformRoleEvent(
        target_user_id=target_id,
        role_code=role_code,
        event_type=expected_event_type,
        actor_type="user",
        actor_subject=str(actor_id),
        reason=normalized_reason,
        details={"action": action, "role_code": role_code},
        idempotency_key=event_key,
    )
    db.add(event)
    db.flush()
    return {
        "event_id": event.id,
        "target_user_id": str(target_id),
        "role_code": role_code,
        "action": action,
        "idempotent_replay": False,
    }


def get_platform_role_history(db: Session, target_user_id: str) -> dict:
    """Return active server-owned roles and a bounded append-only audit history."""
    try:
        target_id = UUID(str(target_user_id))
    except (ValueError, TypeError, AttributeError):
        raise PlatformRoleConflict("The target user identity is invalid.") from None

    events = db.scalars(
        select(PlatformRoleEvent)
        .where(PlatformRoleEvent.target_user_id == target_id)
        .order_by(PlatformRoleEvent.id.desc())
        .limit(100)
    ).all()
    return {
        "target_user_id": str(target_id),
        "roles": get_active_platform_roles(db, target_id),
        "events": [
            {
                "id": event.id,
                "role_code": event.role_code,
                "event_type": event.event_type,
                "actor_type": event.actor_type,
                "actor_subject": event.actor_subject,
                "reason": event.reason,
                "occurred_at": event.occurred_at.isoformat(),
            }
            for event in events
        ],
    }
