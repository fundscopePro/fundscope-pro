"""One-time, explicitly confirmed bootstrap of the first platform administrator.

Run only through the protected GitHub production environment workflow after the
platform-role migration is applied and the target Supabase Auth account is verified.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from uuid import UUID

from sqlalchemy import select, text

from app.auth import get_supabase_user_for_role_assignment
from app.db import SessionLocal, settings
from app.models import PlatformRoleEvent
from app.services.platform_roles import count_active_platform_admins


CONFIRMATION = "BOOTSTRAP PLATFORM ADMIN"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user-id", required=True, help="UUID of the verified Supabase Auth account.")
    parser.add_argument("--reason", required=True, help="Auditable reason for granting initial platform admin.")
    parser.add_argument("--confirm", required=True, help=f"Type {CONFIRMATION!r} exactly.")
    args = parser.parse_args()

    if args.confirm != CONFIRMATION:
        parser.error(f"--confirm must equal {CONFIRMATION!r}")
    if os.environ.get("ALLOW_PLATFORM_ADMIN_BOOTSTRAP") != "1":
        parser.error("ALLOW_PLATFORM_ADMIN_BOOTSTRAP=1 is required.")
    if settings.app_env.lower() != "production":
        parser.error("This one-time bootstrap is restricted to APP_ENV=production.")
    if len(args.reason.strip()) < 20:
        parser.error("--reason must contain at least 20 non-whitespace characters.")

    try:
        user_id = str(UUID(args.user_id))
    except ValueError:
        parser.error("--user-id must be a valid UUID.")

    target = get_supabase_user_for_role_assignment(user_id)
    event_key = hashlib.sha256(
        f"fundscope-initial-platform-admin|{user_id}".encode("utf-8")
    ).hexdigest()

    with SessionLocal() as db:
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            db.execute(text("SELECT pg_advisory_xact_lock(741001, 1)"))

        existing = db.scalar(
            select(PlatformRoleEvent).where(
                PlatformRoleEvent.idempotency_key == event_key
            )
        )
        if existing is not None:
            if (
                existing.target_user_id != UUID(user_id)
                or existing.role_code != "platform_admin"
                or existing.event_type != "granted"
            ):
                raise SystemExit("The bootstrap idempotency record conflicts with this target.")
            print(json.dumps({
                "status": "already_bootstrapped",
                "user_id": user_id,
                "event_id": existing.id,
                "role": "platform_admin",
            }, sort_keys=True))
            return 0

        if count_active_platform_admins(db) != 0:
            raise SystemExit(
                "A platform administrator already exists. Use the authenticated role-management API."
            )

        event = PlatformRoleEvent(
            target_user_id=UUID(user_id),
            role_code="platform_admin",
            event_type="granted",
            actor_type="service",
            actor_subject="github_production_bootstrap_workflow",
            reason=args.reason.strip(),
            details={"bootstrap": True, "target_email": target["email"]},
            idempotency_key=event_key,
        )
        db.add(event)
        db.commit()
        print(json.dumps({
            "status": "bootstrapped",
            "user_id": user_id,
            "event_id": event.id,
            "role": "platform_admin",
        }, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
