"""Server-owned platform role lookup and route guards.

Roles are read from the append-only platform_role_events ledger. A user's
Supabase user_metadata and app_metadata are never consulted for authorization.
There is deliberately no public role-grant endpoint in this foundation.
"""
from __future__ import annotations

from uuid import UUID

from fastapi import Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db import SessionLocal
from app.models import PlatformRoleEvent

PLATFORM_ROLE_CODES = frozenset(
    {"advisor", "researcher", "data_steward", "platform_admin"}
)


def get_active_platform_roles(db: Session, user_id: str | UUID) -> list[str]:
    """Return the latest granted roles for one authenticated user."""
    try:
        normalized_user_id = user_id if isinstance(user_id, UUID) else UUID(str(user_id))
    except (ValueError, TypeError, AttributeError):
        return []

    latest_events = (
        select(
            PlatformRoleEvent.role_code.label("role_code"),
            PlatformRoleEvent.event_type.label("event_type"),
            func.row_number()
            .over(
                partition_by=(
                    PlatformRoleEvent.target_user_id,
                    PlatformRoleEvent.role_code,
                ),
                order_by=(
                    PlatformRoleEvent.occurred_at.desc(),
                    PlatformRoleEvent.id.desc(),
                ),
            )
            .label("row_number"),
        )
        .where(PlatformRoleEvent.target_user_id == normalized_user_id)
        .subquery()
    )
    roles = db.scalars(
        select(latest_events.c.role_code).where(
            latest_events.c.row_number == 1,
            latest_events.c.event_type == "granted",
        )
    ).all()
    return sorted(roles)


def require_platform_roles(*required_roles: str):
    """FastAPI dependency requiring every named server-assigned role."""
    required = frozenset(required_roles)
    if not required or not required.issubset(PLATFORM_ROLE_CODES):
        raise ValueError("At least one valid platform role must be specified.")

    def dependency(current_user: dict = Depends(get_current_user)) -> dict:
        with SessionLocal() as db:
            assigned_roles = get_active_platform_roles(db, current_user["id"])
        if not required.issubset(assigned_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account does not have the required platform permission.",
            )
        return {**current_user, "roles": assigned_roles}

    return dependency


def require_any_platform_role(*allowed_roles: str):
    """FastAPI dependency requiring at least one server-assigned platform role."""
    allowed = frozenset(allowed_roles)
    if not allowed or not allowed.issubset(PLATFORM_ROLE_CODES):
        raise ValueError("At least one valid platform role must be specified.")

    def dependency(current_user: dict = Depends(get_current_user)) -> dict:
        with SessionLocal() as db:
            assigned_roles = get_active_platform_roles(db, current_user["id"])
        if not allowed.intersection(assigned_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This account does not have the required platform permission.",
            )
        return {**current_user, "roles": assigned_roles}

    return dependency
