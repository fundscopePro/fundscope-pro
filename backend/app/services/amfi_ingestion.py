"""Controlled, source-traceable ingestion of official AMFI MF and SIF NAV feeds."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    DataQualityCheck, FundScheme, IngestionRun, NavObservation, NavSourceObservation,
    NavReconciliationCase, NavReconciliationEvent, Provider, SchemeIdentifier,
    SchemeMetadataSnapshot, utc_now,
)
from app.providers.amfi import parse_amfi_nav
from app.providers.amfi_client import AMFI_MF_NAV_URL, AMFI_SIF_NAV_URL
from app.providers.raw_archive import RawArchiveStore
from app.services.raw_source_archival import archive_source_payload

PARSER_VERSION = "amfi-8col-legacy6-v1"


def _validate_nav_dates(rows, *, as_of: datetime) -> None:
    """Reject NAV observations later than the retrieval date in Indian market time.

    AMFI NAV effective dates are Indian calendar dates. Compare against the
    retrieval timestamp converted to Asia/Kolkata, not its UTC calendar date.
    Naive timestamps are treated as UTC for backwards compatibility with
    existing stored timestamps; new callers should pass timezone-aware values.
    """
    if as_of.tzinfo is None:
        as_of = as_of.replace(tzinfo=timezone.utc)
    market_date = as_of.astimezone(ZoneInfo("Asia/Kolkata")).date()
    future_rows = [row for row in rows if row.nav_date > market_date]
    if future_rows:
        codes = ", ".join(row.scheme_code for row in future_rows[:5])
        suffix = "..." if len(future_rows) > 5 else ""
        raise ValueError(
            f"AMFI feed contains future-dated NAV observations relative to "
            f"{market_date.isoformat()}: {codes}{suffix}"
        )


def _validate_feed_integrity(rows) -> None:
    """Reject ambiguous duplicate scheme records before any NAV writes.

    A single official snapshot must contain at most one row per provider scheme
    code. Even byte-for-byte duplicate rows are rejected: silently deduplicating
    would hide a source-feed anomaly and make row counts misleading.
    """
    seen: set[str] = set()
    for row in rows:
        if row.scheme_code in seen:
            raise ValueError(
                f"AMFI feed contains duplicate scheme code {row.scheme_code}; "
                "the entire feed was rejected before NAV writes"
            )
        seen.add(row.scheme_code)


@dataclass(frozen=True)
class IngestionSummary:
    run_id: int
    provider_code: str
    status: str
    records_seen: int
    records_written: int
    schemes_created: int
    conflicts: int
    archive_key: str


def _capture_nav_source_observation(
    db: Session,
    *,
    row,
    scheme: FundScheme,
    provider: Provider,
    fund_type: str,
    archive,
    run: IngestionRun,
    source_url: str,
    retrieved_at: datetime,
) -> tuple[NavSourceObservation, bool]:
    """Persist one immutable candidate, idempotent within its exact raw archive."""
    fingerprint = sha256(row.raw_line.strip().encode("utf-8")).hexdigest()
    existing = db.scalar(
        select(NavSourceObservation).where(
            NavSourceObservation.raw_source_archive_id == archive.id,
            NavSourceObservation.row_fingerprint == fingerprint,
        )
    )
    if existing is not None:
        expected = (
            existing.scheme_id == scheme.id
            and existing.provider_id == provider.id
            and existing.dataset == fund_type
            and existing.effective_date == row.nav_date
            and Decimal(existing.nav) == row.nav
            and existing.raw_value == row.raw_nav_value
            and existing.provider_code == provider.code
        )
        if not expected:
            raise ValueError(
                "Archived AMFI row fingerprint resolves to different normalized evidence; "
                "refusing to reuse or mutate the immutable source observation."
            )
        return existing, False

    candidate = NavSourceObservation(
        scheme_id=scheme.id,
        provider_id=provider.id,
        provider_code=provider.code,
        dataset=fund_type,
        effective_date=row.nav_date,
        retrieved_at=retrieved_at,
        source_url=source_url,
        raw_source_archive_id=archive.id,
        ingestion_run_id=run.id,
        source_record_key=row.scheme_code,
        row_fingerprint=fingerprint,
        raw_value=row.raw_nav_value,
        nav=row.nav,
        currency="INR",
        parser_version=PARSER_VERSION,
        validation_state="parsed",
    )
    return candidate, True


def _record_nav_discrepancy(
    db: Session,
    *,
    scheme: FundScheme,
    candidate: NavSourceObservation,
    fund_type: str,
    currency: str,
    archive_id: int,
    run: IngestionRun,
    is_new_candidate: bool,
) -> None:
    """Open/reopen a case and append a single event for each new source candidate."""
    if not is_new_candidate:
        return

    case = db.scalar(
        select(NavReconciliationCase).where(
            NavReconciliationCase.scheme_id == scheme.id,
            NavReconciliationCase.effective_date == candidate.effective_date,
            NavReconciliationCase.dataset == fund_type,
            NavReconciliationCase.currency == currency,
        )
    )
    if case is None:
        case = NavReconciliationCase(
            scheme_id=scheme.id,
            effective_date=candidate.effective_date,
            dataset=fund_type,
            currency=currency,
            status="open",
        )
        db.add(case)
        db.flush()
    elif case.status == "resolved":
        case.status = "reopened"
        case.resolved_at = None
        db.add(NavReconciliationEvent(
            case_id=case.id,
            source_observation_id=candidate.id,
            event_type="reopened",
            actor_type="service",
            actor_subject=f"ingestion_run:{run.id}",
            reason="A new archived source candidate conflicts with the previously resolved NAV case.",
            details={"archive_id": archive_id, "provider_code": candidate.provider_code},
            idempotency_key=f"amfi:{archive_id}:{candidate.row_fingerprint}:reopened",
        ))

    case.updated_at = utc_now()
    db.add(NavReconciliationEvent(
        case_id=case.id,
        source_observation_id=candidate.id,
        event_type="marked_discrepant",
        actor_type="service",
        actor_subject=f"ingestion_run:{run.id}",
        reason="Incoming archived AMFI NAV differs from the retained canonical observation for the same scheme and effective date.",
        details={
            "incoming_nav": str(candidate.nav),
            "currency": currency,
            "archive_id": archive_id,
            "provider_code": candidate.provider_code,
        },
        idempotency_key=f"amfi:{archive_id}:{candidate.row_fingerprint}:marked_discrepant",
    ))


def ingest_amfi_payload(
    db: Session,
    archive_store: RawArchiveStore,
    *,
    fund_type: str,
    payload: bytes,
    retrieved_at: datetime | None = None,
) -> IngestionSummary:
    """Archive then ingest one exact AMFI payload.

    Existing NAV observations are never silently overwritten. A changed value for
    the same scheme/date is marked as a discrepancy for a later reconciliation flow.
    """
    if fund_type not in {"mutual_fund", "sif"}:
        raise ValueError("fund_type must be 'mutual_fund' or 'sif'")
    provider_code = "AMFI_MF" if fund_type == "mutual_fund" else "AMFI_SIF"
    source_url = AMFI_MF_NAV_URL if fund_type == "mutual_fund" else AMFI_SIF_NAV_URL
    dataset = "nav"

    provider = db.scalar(select(Provider).where(Provider.code == provider_code))
    if provider is None:
        provider = Provider(
            code=provider_code,
            name="AMFI Mutual Fund NAV" if fund_type == "mutual_fund" else "AMFI SIF NAV",
            authority="primary",
            terms_url="https://www.amfiindia.com/",
            enabled=True,
        )
        db.add(provider)
        db.flush()

    run = IngestionRun(
        provider_code=provider_code,
        dataset=dataset,
        status="running",
        started_at=retrieved_at or utc_now(),
        source_url=source_url,
        records_seen=0,
        records_written=0,
    )
    db.add(run)
    # Persist the attempt first so archive-service failures are auditable too.
    # No scheme or NAV data is written until the exact payload is durably archived.
    db.commit()
    current_check = "archive_integrity"

    try:
        archive, _ = archive_source_payload(
            db, archive_store,
            provider_code=provider_code,
            dataset=dataset,
            source_url=source_url,
            payload=payload,
            parser_version=PARSER_VERSION,
            retrieved_at=retrieved_at,
        )
        run.raw_source_archive_id = archive.id
        db.add(DataQualityCheck(
            provider_code=provider_code,
            dataset=dataset,
            check_type="archive_integrity",
            entity_type="ingestion_run",
            entity_id=run.id,
            status="passed",
            severity="info",
            message="Exact source payload was archived and its SHA-256, byte size, and storage key were validated.",
            observed_value=archive.content_sha256,
            expected_value="matching source payload digest",
            ingestion_run_id=run.id,
        ))
        db.commit()

        current_check = "feed_parse"
        content = payload.decode("utf-8-sig")
        rows = parse_amfi_nav(content, fund_type=fund_type)
        db.add(DataQualityCheck(
            provider_code=provider_code,
            dataset=dataset,
            check_type="feed_parse",
            entity_type="ingestion_run",
            entity_id=run.id,
            status="passed",
            severity="info",
            message="AMFI payload parsed without malformed recognized rows.",
            observed_value=str(len(rows)),
            expected_value="valid parsed rows",
            ingestion_run_id=run.id,
        ))

        current_check = "feed_nonempty"
        if not rows:
            raise ValueError("AMFI payload contained no valid NAV rows; no NAV records were written")
        db.add(DataQualityCheck(
            provider_code=provider_code,
            dataset=dataset,
            check_type="feed_nonempty",
            entity_type="ingestion_run",
            entity_id=run.id,
            status="passed",
            severity="info",
            message="AMFI feed contains at least one valid NAV row.",
            observed_value=str(len(rows)),
            expected_value="at least 1 row",
            ingestion_run_id=run.id,
        ))

        current_check = "feed_integrity"
        _validate_feed_integrity(rows)
        db.add(DataQualityCheck(
            provider_code=provider_code,
            dataset=dataset,
            check_type="feed_integrity",
            entity_type="ingestion_run",
            entity_id=run.id,
            status="passed",
            severity="info",
            message="No duplicate provider scheme codes were found.",
            observed_value=str(len(rows)),
            expected_value="unique scheme codes",
            ingestion_run_id=run.id,
        ))

        current_check = "nav_date_validation"
        _validate_nav_dates(rows, as_of=retrieved_at or utc_now())
        db.add(DataQualityCheck(
            provider_code=provider_code,
            dataset=dataset,
            check_type="nav_date_validation",
            entity_type="ingestion_run",
            entity_id=run.id,
            status="passed",
            severity="info",
            message="All NAV effective dates are valid and not later than the India market retrieval date.",
            observed_value=max(row.nav_date for row in rows).isoformat(),
            expected_value="no future-dated NAV rows",
            ingestion_run_id=run.id,
        ))

        current_check = "scheme_persistence"
        run.records_seen = len(rows)
        schemes_created = records_written = conflicts = 0
        for row in rows:
            scheme = db.scalar(
                select(FundScheme).where(
                    FundScheme.provider_id == provider.id,
                    FundScheme.provider_scheme_code == row.scheme_code,
                )
            )
            if scheme is None:
                scheme = FundScheme(
                    provider_id=provider.id,
                    provider_scheme_code=row.scheme_code,
                    name=row.scheme_name,
                    fund_type=fund_type,
                    plan=row.plan,
                    option=row.option,
                    category=row.category,
                    active=True,
                )
                db.add(scheme)
                db.flush()
                schemes_created += 1
            metadata_values = {
                "name": row.scheme_name,
                "plan": row.plan,
                "option": row.option,
                "category": row.category,
            }
            latest_metadata = db.scalar(
                select(SchemeMetadataSnapshot)
                .where(SchemeMetadataSnapshot.scheme_id == scheme.id)
                .order_by(
                    SchemeMetadataSnapshot.effective_date.desc(),
                    SchemeMetadataSnapshot.captured_at.desc(),
                    SchemeMetadataSnapshot.id.desc(),
                )
                .limit(1)
            )
            existing_metadata_snapshot = db.scalar(
                select(SchemeMetadataSnapshot).where(
                    SchemeMetadataSnapshot.scheme_id == scheme.id,
                    SchemeMetadataSnapshot.raw_source_archive_id == archive.id,
                )
            )
            if (
                existing_metadata_snapshot is None
                and (
                    latest_metadata is None or any(
                        getattr(latest_metadata, field) != value
                        for field, value in metadata_values.items()
                    )
                )
            ):
                db.add(SchemeMetadataSnapshot(
                    scheme_id=scheme.id,
                    raw_source_archive_id=archive.id,
                    effective_date=row.nav_date,
                    captured_at=retrieved_at or utc_now(),
                    **metadata_values,
                ))

            # A later-retrieved historical feed must not roll the searchable
            # current projection backwards. Metadata history remains effective-
            # dated, so compare market dates rather than retrieval timestamps.
            is_current_metadata = (
                latest_metadata is None or row.nav_date >= latest_metadata.effective_date
            )
            if is_current_metadata:
                for field, value in metadata_values.items():
                    setattr(scheme, field, value)
                # Existing lifecycle state is not inferred from feed presence.
                # Only explicit lifecycle reconciliation may reactivate a scheme.

            identifiers = (
                ("ISIN", row.isin_growth_or_payout),
                ("ISIN_REINVESTMENT", row.isin_reinvestment),
            )
            for identifier_type, identifier_value in identifiers:
                if not identifier_value:
                    continue
                existing_identifier_period = db.scalar(
                    select(SchemeIdentifier).where(
                        SchemeIdentifier.scheme_id == scheme.id,
                        SchemeIdentifier.identifier_type == identifier_type,
                        SchemeIdentifier.identifier_value == identifier_value,
                        SchemeIdentifier.valid_from == row.nav_date,
                    )
                )
                if existing_identifier_period is not None:
                    continue

                active_identifiers = db.scalars(
                    select(SchemeIdentifier).where(
                        SchemeIdentifier.scheme_id == scheme.id,
                        SchemeIdentifier.identifier_type == identifier_type,
                        SchemeIdentifier.valid_to.is_(None),
                    )
                ).all()
                active_same = next(
                    (item for item in active_identifiers
                     if item.identifier_value == identifier_value),
                    None,
                )
                if (
                    active_same is not None
                    and (active_same.valid_from is None or active_same.valid_from <= row.nav_date)
                ):
                    continue

                # Backfilled rows can arrive after a newer identifier period is
                # already active. Preserve that future period and bound the
                # historical period to the day before it begins.
                future_starts = [
                    item.valid_from for item in active_identifiers
                    if item.valid_from is not None and item.valid_from > row.nav_date
                ]
                for previous_identifier in active_identifiers:
                    if (
                        previous_identifier.valid_from is None
                        or previous_identifier.valid_from <= row.nav_date
                    ):
                        previous_identifier.valid_to = row.nav_date - timedelta(days=1)

                next_period_start = min(future_starts) if future_starts else None
                db.add(SchemeIdentifier(
                    scheme_id=scheme.id,
                    identifier_type=identifier_type,
                    identifier_value=identifier_value,
                    valid_from=row.nav_date,
                    valid_to=(
                        next_period_start - timedelta(days=1)
                        if next_period_start is not None else None
                    ),
                ))

            candidate, is_new_candidate = _capture_nav_source_observation(
                db,
                row=row,
                scheme=scheme,
                provider=provider,
                fund_type=fund_type,
                archive=archive,
                run=run,
                source_url=source_url,
                retrieved_at=retrieved_at or utc_now(),
            )
            if is_new_candidate:
                db.add(candidate)
                db.flush()

            observation = db.scalar(
                select(NavObservation).where(
                    NavObservation.scheme_id == scheme.id,
                    NavObservation.effective_date == row.nav_date,
                    NavObservation.provider_id == provider.id,
                )
            )
            if observation is None:
                db.add(NavObservation(
                    scheme_id=scheme.id,
                    provider_id=provider.id,
                    effective_date=row.nav_date,
                    nav=row.nav,
                    currency="INR",
                    source_url=source_url,
                    retrieved_at=retrieved_at or utc_now(),
                    raw_payload_ref=archive.storage_key,
                    raw_source_archive_id=archive.id,
                    source_observation_id=candidate.id,
                    raw_value=row.raw_nav_value,
                    parser_version=PARSER_VERSION,
                    quality_state="unverified",
                    quality_reason="Official AMFI source; independent reconciliation not yet performed.",
                ))
                records_written += 1
            elif Decimal(observation.nav) != row.nav:
                observation.quality_state = "discrepancy"
                observation.quality_reason = (
                    "The official AMFI feed differs from the previously ingested value "
                    "for the same scheme and effective date. Previous value retained pending reconciliation."
                )
                conflicts += 1
                _record_nav_discrepancy(
                    db,
                    scheme=scheme,
                    candidate=candidate,
                    fund_type=fund_type,
                    currency="INR",
                    archive_id=archive.id,
                    run=run,
                    is_new_candidate=is_new_candidate,
                )
                db.add(DataQualityCheck(
                    provider_code=provider_code,
                    dataset=dataset,
                    check_type="nav_value_conflict",
                    entity_type="nav_observation",
                    entity_id=observation.id,
                    status="warning",
                    severity="warning",
                    message="Incoming AMFI NAV differs from the retained observation for the same scheme and effective date.",
                    observed_value=str(row.nav),
                    expected_value=str(observation.nav),
                    ingestion_run_id=run.id,
                ))

        db.add(DataQualityCheck(
            provider_code=provider_code,
            dataset=dataset,
            check_type="scheme_persistence",
            entity_type="ingestion_run",
            entity_id=run.id,
            status="passed",
            severity="info",
            message="Scheme metadata, identifier history, immutable NAV source evidence, reconciliation events, and canonical NAV observations were persisted atomically.",
            observed_value=str(records_written),
            expected_value="all accepted rows committed without partial writes",
            ingestion_run_id=run.id,
        ))
        run.records_seen = len(rows)
        run.records_written = records_written
        run.status = "completed_with_warnings" if conflicts else "completed"
        run.finished_at = utc_now()
        run.error_message = f"{conflicts} NAV value conflict(s) require reconciliation." if conflicts else None
        db.commit()
        return IngestionSummary(
            run_id=run.id,
            provider_code=provider_code,
            status=run.status,
            records_seen=len(rows),
            records_written=records_written,
            schemes_created=schemes_created,
            conflicts=conflicts,
            archive_key=archive.storage_key,
        )
    except Exception as exc:
        db.rollback()
        failed_run = db.get(IngestionRun, run.id)
        if failed_run is not None:
            failed_run.status = "failed"
            failed_run.finished_at = utc_now()
            failed_run.error_message = str(exc)[:4000]
            db.add(DataQualityCheck(
                provider_code=provider_code,
                dataset=dataset,
                check_type=current_check,
                entity_type="ingestion_run",
                entity_id=failed_run.id,
                status="failed",
                severity="error",
                message=str(exc)[:4000],
                observed_value=None,
                expected_value="ingestion quality gate passed",
                ingestion_run_id=failed_run.id,
            ))
            db.commit()
        raise


def ingest_latest_amfi_feed(
    db: Session,
    archive_store: RawArchiveStore,
    *,
    fund_type: str,
    client=None,
) -> IngestionSummary:
    """Download an official AMFI feed and pass its exact bytes to raw-first ingestion."""
    from app.providers.amfi_client import fetch_nav_bytes

    if fund_type == "mutual_fund":
        source_url = AMFI_MF_NAV_URL
    elif fund_type == "sif":
        source_url = AMFI_SIF_NAV_URL
    else:
        raise ValueError("fund_type must be 'mutual_fund' or 'sif'")
    payload = fetch_nav_bytes(source_url, client)
    return ingest_amfi_payload(
        db, archive_store, fund_type=fund_type, payload=payload,
    )
