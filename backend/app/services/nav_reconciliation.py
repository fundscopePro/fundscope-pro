"""Governed NAV reconciliation decisions for authorized data stewards."""

from __future__ import annotations

from hashlib import sha256
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    NavObservation,
    NavReconciliationCase,
    NavReconciliationEvent,
    NavSourceObservation,
    RawSourceArchive,
    utc_now,
)


class ReconciliationNotFound(Exception):
    pass


class ReconciliationConflict(Exception):
    pass


def _idempotency_key(reviewer_id: str, request_key: str, suffix: str) -> str:
    raw = f"fundscope-nav-review|{reviewer_id}|{request_key}|{suffix}"
    return sha256(raw.encode("utf-8")).hexdigest()


def _latest_candidate_events(events: list[NavReconciliationEvent]) -> dict[int, str]:
    latest: dict[int, str] = {}
    for event in events:
        if event.source_observation_id is not None:
            latest[event.source_observation_id] = event.event_type
    return latest


def review_nav_candidate(
    db: Session,
    *,
    case_id: int,
    source_observation_id: int,
    action: str,
    reviewer_id: str,
    reason: str,
    idempotency_key: str,
) -> dict:
    """Accept or reject one pending candidate; never promote trust to verified."""
    if action not in {"accept", "reject"}:
        raise ValueError("Action must be accept or reject.")
    try:
        reviewer_uuid = UUID(str(reviewer_id))
    except (ValueError, TypeError, AttributeError):
        raise ReconciliationConflict("The authenticated reviewer identity is invalid.") from None

    decision_type = "accepted" if action == "accept" else "rejected"
    decision_key = _idempotency_key(str(reviewer_uuid), idempotency_key, "decision")
    existing = db.scalar(
        select(NavReconciliationEvent).where(
            NavReconciliationEvent.idempotency_key == decision_key
        )
    )
    if existing is not None:
        if (
            existing.case_id != case_id
            or existing.source_observation_id != source_observation_id
            or existing.event_type != decision_type
            or existing.actor_subject != str(reviewer_uuid)
            or existing.reason != reason
        ):
            raise ReconciliationConflict(
                "This idempotency key was already used for a different decision."
            )
        case = db.get(NavReconciliationCase, case_id)
        if case is None:
            raise ReconciliationNotFound("Reconciliation case not found.")
        return {
            "case_id": case.id,
            "case_status": case.status,
            "decision_event_id": existing.id,
            "canonical_nav_updated": action == "accept",
            "idempotent_replay": True,
        }

    case = db.scalar(
        select(NavReconciliationCase)
        .where(NavReconciliationCase.id == case_id)
        .with_for_update()
    )
    if case is None:
        raise ReconciliationNotFound("Reconciliation case not found.")
    if case.status == "resolved":
        raise ReconciliationConflict("This reconciliation case is already resolved.")

    candidate = db.get(NavSourceObservation, source_observation_id)
    if candidate is None or (
        candidate.scheme_id != case.scheme_id
        or candidate.effective_date != case.effective_date
        or candidate.dataset != case.dataset
        or candidate.currency != case.currency
    ):
        raise ReconciliationNotFound(
            "The selected source observation does not belong to this reconciliation case."
        )

    events = db.scalars(
        select(NavReconciliationEvent)
        .where(NavReconciliationEvent.case_id == case.id)
        .order_by(NavReconciliationEvent.id)
    ).all()
    latest = _latest_candidate_events(events)
    if latest.get(candidate.id) not in {"candidate_added", "marked_discrepant"}:
        raise ReconciliationConflict(
            "Only a pending discrepancy candidate can receive a review decision."
        )

    pending_other_ids = {
        observation_id
        for observation_id, event_type in latest.items()
        if event_type in {"candidate_added", "marked_discrepant"}
        and observation_id != candidate.id
    }
    if action == "accept" and pending_other_ids:
        raise ReconciliationConflict(
            "Resolve every other pending candidate before accepting one NAV value."
        )

    canonical = db.scalar(
        select(NavObservation)
        .where(
            NavObservation.scheme_id == case.scheme_id,
            NavObservation.effective_date == case.effective_date,
            NavObservation.provider_id == candidate.provider_id,
        )
        .with_for_update()
    )
    if canonical is None:
        raise ReconciliationConflict(
            "The canonical NAV projection is missing; this case requires manual investigation."
        )

    if action == "accept":
        archive = db.get(RawSourceArchive, candidate.raw_source_archive_id)
        if archive is None:
            raise ReconciliationConflict(
                "The selected source archive is missing; the canonical NAV was not changed."
            )
        previous_source_id = canonical.source_observation_id
        if previous_source_id is not None and previous_source_id != candidate.id:
            db.add(
                NavReconciliationEvent(
                    case_id=case.id,
                    source_observation_id=previous_source_id,
                    event_type="superseded",
                    actor_type="user",
                    actor_subject=str(reviewer_uuid),
                    reason="The reviewer accepted a different source candidate as the canonical NAV.",
                    details={"selected_source_observation_id": candidate.id},
                    idempotency_key=_idempotency_key(
                        str(reviewer_uuid), idempotency_key, "superseded"
                    ),
                )
            )
        canonical.nav = candidate.nav
        canonical.source_url = candidate.source_url
        canonical.raw_value = candidate.raw_value
        canonical.retrieved_at = candidate.retrieved_at
        canonical.published_at = candidate.published_at
        canonical.raw_source_archive_id = candidate.raw_source_archive_id
        canonical.raw_payload_ref = archive.storage_key
        canonical.source_observation_id = candidate.id
        canonical.parser_version = candidate.parser_version
        canonical.quality_state = "unverified"
        canonical.quality_reason = (
            "A data steward selected this archived source observation as the canonical value. "
            "This decision does not independently establish source verification or corroboration."
        )

    db.add(
        NavReconciliationEvent(
            case_id=case.id,
            source_observation_id=candidate.id,
            event_type=decision_type,
            actor_type="user",
            actor_subject=str(reviewer_uuid),
            reason=reason.strip(),
            details={
                "action": action,
                "canonical_nav_updated": action == "accept",
            },
            idempotency_key=decision_key,
        )
    )
    db.flush()

    refreshed_events = db.scalars(
        select(NavReconciliationEvent)
        .where(NavReconciliationEvent.case_id == case.id)
        .order_by(NavReconciliationEvent.id)
    ).all()
    remaining = {
        observation_id
        for observation_id, event_type in _latest_candidate_events(refreshed_events).items()
        if event_type in {"candidate_added", "marked_discrepant"}
    }
    if not remaining:
        case.status = "resolved"
        case.resolved_at = utc_now()
        if action == "reject" and canonical.quality_state == "discrepancy":
            canonical.quality_state = "unverified"
            canonical.quality_reason = (
                "The conflicting candidate was rejected by an authorized data steward. "
                "The retained canonical value remains unverified."
            )
        db.add(
            NavReconciliationEvent(
                case_id=case.id,
                source_observation_id=None,
                event_type="case_closed",
                actor_type="user",
                actor_subject=str(reviewer_uuid),
                reason="All discrepancy candidates in this case have received a review decision.",
                details={"resolution_action": action},
                idempotency_key=_idempotency_key(
                    str(reviewer_uuid), idempotency_key, "case-closed"
                ),
            )
        )
    else:
        case.status = "open"
        case.resolved_at = None

    case.updated_at = utc_now()
    db.flush()
    decision_event = db.scalar(
        select(NavReconciliationEvent).where(
            NavReconciliationEvent.idempotency_key == decision_key
        )
    )
    return {
        "case_id": case.id,
        "case_status": case.status,
        "decision_event_id": decision_event.id,
        "canonical_nav_updated": action == "accept",
        "idempotent_replay": False,
    }
