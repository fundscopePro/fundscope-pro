"""Persisted quality checks for ingested NAV observations."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import DataQualityCheck, NavObservation


@dataclass(frozen=True)
class QualityCheckSummary:
    provider_code: str
    checks_run: int
    passed: int
    warnings: int
    failed: int


def run_nav_quality_checks(
    db: Session,
    *,
    provider_code: str,
    checked_at: datetime | None = None,
    stale_after_days: int = 5,
) -> QualityCheckSummary:
    """Evaluate NAV validity, raw-value consistency and feed freshness.

    This does not certify data as verified. Passing checks only means the values
    passed these mechanical controls; independent-source reconciliation remains
    a separate requirement.
    """
    if stale_after_days < 1:
        raise ValueError("stale_after_days must be at least 1")
    now = checked_at or datetime.now(timezone.utc)
    observations = list(db.scalars(
        select(NavObservation).where(NavObservation.provider_id.in_(
            select(NavObservation.provider_id).where(
                NavObservation.provider_id == NavObservation.provider_id
            )
        ))
    )) if False else list(db.scalars(
        select(NavObservation).where(
            NavObservation.provider_id == select(NavObservation.provider_id)
            .where(NavObservation.provider_id == NavObservation.provider_id)
            .scalar_subquery()
        )
    )) if False else None
    # Resolve provider through the scheme's source code without relying on a
    # denormalized provider_code column on observations.
    from app.models import Provider, FundScheme
    provider = db.scalar(select(Provider).where(Provider.code == provider_code))
    if provider is None:
        raise ValueError(f"Unknown provider_code: {provider_code}")
    observations = list(db.scalars(
        select(NavObservation).where(NavObservation.provider_id == provider.id)
    ))
    results: list[DataQualityCheck] = []

    for observation in observations:
        try:
            nav = Decimal(observation.nav)
            valid_nav = nav.is_finite() and nav > 0
        except (InvalidOperation, TypeError, ValueError):
            valid_nav = False
            nav = None
        results.append(DataQualityCheck(
            provider_code=provider_code, dataset="nav",
            check_type="nav_positive_finite", entity_type="nav_observation",
            entity_id=observation.id, status="passed" if valid_nav else "failed",
            severity="error", message="NAV is positive and finite." if valid_nav else "NAV must be a positive finite decimal.",
            observed_value=str(observation.nav), expected_value="finite decimal > 0", checked_at=now,
        ))
        try:
            raw_nav = Decimal(observation.raw_value)
            raw_matches = nav is not None and raw_nav == nav
        except (InvalidOperation, TypeError, ValueError):
            raw_matches = False
        results.append(DataQualityCheck(
            provider_code=provider_code, dataset="nav",
            check_type="raw_value_consistency", entity_type="nav_observation",
            entity_id=observation.id, status="passed" if raw_matches else "failed",
            severity="error", message="Raw and normalized NAV values agree." if raw_matches else "Raw NAV value does not match the normalized NAV.",
            observed_value=observation.raw_value, expected_value=str(observation.nav), checked_at=now,
        ))

    latest_date = db.scalar(
        select(func.max(NavObservation.effective_date)).where(NavObservation.provider_id == provider.id)
    )
    if latest_date is None:
        freshness_status, freshness_severity = "failed", "error"
        freshness_message = "No NAV observations exist for this provider."
        observed = None
    else:
        age_days = (now.date() - latest_date).days
        is_stale = age_days > stale_after_days
        freshness_status = "warning" if is_stale else "passed"
        freshness_severity = "warning"
        freshness_message = "Latest NAV observation is stale." if is_stale else "Latest NAV observation is within the configured freshness window."
        observed = f"{latest_date.isoformat()} ({age_days} days old)"
    results.append(DataQualityCheck(
        provider_code=provider_code, dataset="nav",
        check_type="latest_nav_freshness", entity_type="provider",
        entity_id=provider.id, status=freshness_status, severity=freshness_severity,
        message=freshness_message, observed_value=observed,
        expected_value=f"no more than {stale_after_days} days old", checked_at=now,
    ))
    db.add_all(results)
    db.commit()
    return QualityCheckSummary(
        provider_code=provider_code,
        checks_run=len(results),
        passed=sum(item.status == "passed" for item in results),
        warnings=sum(item.status == "warning" for item in results),
        failed=sum(item.status == "failed" for item in results),
    )
