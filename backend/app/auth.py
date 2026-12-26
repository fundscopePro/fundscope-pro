"""Supabase Auth token verification for protected API routes.

The API delegates token validation to Supabase Auth's /user endpoint. This works
for both legacy symmetric and current asymmetric signing-key configurations
without handling or storing the project's JWT signing secret in application code.
"""
from __future__ import annotations

from uuid import UUID

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db import settings

_bearer = HTTPBearer(auto_error=False)
_AUTH_TIMEOUT_SECONDS = 5.0
_MAX_ACCESS_TOKEN_LENGTH = 8192


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict[str, str | None]:
    """Return a minimal, Auth-server-verified identity for protected endpoints."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid Bearer access token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    if not token or len(token) > _MAX_ACCESS_TOKEN_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication verification is not configured on this API.",
        )

    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/user"
    try:
        response = httpx.get(
            url,
            headers={
                "apikey": settings.supabase_service_role_key,
                "Authorization": f"Bearer {token}",
            },
            timeout=_AUTH_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service is temporarily unavailable.",
        ) from None

    if response.status_code in (401, 403):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if response.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service could not verify the access token.",
        )

    try:
        user = response.json()
        user_id = str(UUID(str(user["id"])))
    except (ValueError, TypeError, KeyError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication service returned an invalid user identity.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    if user.get("is_anonymous") is True:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Anonymous sessions cannot access account features.",
        )

    # Do not return user_metadata or app_metadata as authorization claims.
    # Product roles and tenant membership must come from server-owned records.
    email = user.get("email")
    return {"id": user_id, "email": email if isinstance(email, str) else None}


class SupabaseAdminUnavailable(Exception):
    """The Supabase Auth Admin API could not verify a target account."""


class SupabaseUserNotFound(Exception):
    """The requested Auth user does not exist."""


class SupabaseUserNotEligible(Exception):
    """The target account is anonymous or has no confirmed identity."""


def get_supabase_user_for_role_assignment(user_id: str) -> dict[str, str | None]:
    """Verify a target account exists and has a confirmed, non-anonymous identity."""
    try:
        normalized_id = str(UUID(str(user_id)))
    except (ValueError, TypeError, AttributeError):
        raise SupabaseUserNotFound("The target user ID is invalid.") from None

    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise SupabaseAdminUnavailable("Supabase Auth administration is not configured.")

    key = settings.supabase_service_role_key
    headers = {"apikey": key}
    # Legacy service_role JWT keys also need a bearer claim for Auth admin routes.
    # New sb_secret_ keys authenticate through the apikey header alone.
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"

    try:
        response = httpx.get(
            f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users/{normalized_id}",
            headers=headers,
            timeout=_AUTH_TIMEOUT_SECONDS,
        )
    except httpx.HTTPError:
        raise SupabaseAdminUnavailable("Supabase Auth Admin API is temporarily unavailable.") from None

    if response.status_code == 404:
        raise SupabaseUserNotFound("The target user does not exist in Supabase Auth.")
    if response.status_code != 200:
        raise SupabaseAdminUnavailable(
            "Supabase Auth Admin API could not verify the target user."
        )

    try:
        payload = response.json()
        user = payload.get("user", payload) if isinstance(payload, dict) else None
        if not isinstance(user, dict) or str(UUID(str(user["id"]))) != normalized_id:
            raise ValueError("Unexpected Auth user response.")
    except (ValueError, TypeError, KeyError):
        raise SupabaseAdminUnavailable(
            "Supabase Auth Admin API returned an invalid user response."
        ) from None

    if user.get("is_anonymous") is True:
        raise SupabaseUserNotEligible("Anonymous accounts cannot receive platform roles.")
    if not user.get("email_confirmed_at") and not user.get("phone_confirmed_at"):
        raise SupabaseUserNotEligible(
            "The target account must confirm its email address or phone before receiving a platform role."
        )

    email = user.get("email")
    return {
        "id": normalized_id,
        "email": email if isinstance(email, str) else None,
    }
