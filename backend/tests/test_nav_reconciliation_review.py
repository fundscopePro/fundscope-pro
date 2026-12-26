from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import (
    FundScheme,
    NavObservation,
    NavReconciliationCase,
    NavReconciliationEvent,
    NavSourceObservation,
    Provider,
    RawSourceArchive,
)
from app.services.nav_reconciliation import (
    ReconciliationConflict,
    review_nav_candidate,
)

REVIEWER_ID = "b5d8b7d8-13b5-4f0e-8b57-c61b83f6d2ad"


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    with factory() as db:
        yield db
    engine.dispose()


def seed_case(db, *, second_nav="12.9999", third_nav=None):
    provider = Provider(code="AMFI_MF", name="AMFI Mutual Funds", authority="primary", enabled=True)
    db.add(provider)
    db.flush()
    scheme = FundScheme(
        provider_id=provider.id,
        provider_scheme_code="100001",
        name="Example Equity Fund",
        fund_type="mutual_fund",
        active=True,
    )
    db.add(scheme)
    db.flush()
    archive1 = RawSourceArchive(
        provider_code="AMFI_MF",
        dataset="mutual_fund",
        source_url="https://provider.example/nav.txt",
        retrieved_at=datetime(2026, 12, 20, tzinfo=timezone.utc),
        content_sha256="a" * 64,
        byte_size=100,
        storage_key="test/archive-1.txt",
        parser_version="1",
    )
    archive2 = RawSourceArchive(
        provider_code="AMFI_MF",
        dataset="mutual_fund",
        source_url="https://provider.example/nav.txt",
        retrieved_at=datetime(2026, 12, 21, tzinfo=timezone.utc),
        content_sha256="b" * 64,
        byte_size=101,
        storage_key="test/archive-2.txt",
        parser_version="1",
    )
    db.add_all([archive1, archive2])
    db.flush()
    canonical_source = NavSourceObservation(
        scheme_id=scheme.id,
        provider_id=provider.id,
        provider_code=provider.code,
        dataset="mutual_fund",
        effective_date=date(2026, 12, 20),
        retrieved_at=archive1.retrieved_at,
        source_url=archive1.source_url,
        raw_source_archive_id=archive1.id,
        row_fingerprint="c" * 64,
        raw_value="12.3456",
        nav=Decimal("12.3456"),
        currency="INR",
        parser_version="1",
        validation_state="parsed",
    )
    conflict_source = NavSourceObservation(
        scheme_id=scheme.id,
        provider_id=provider.id,
        provider_code=provider.code,
        dataset="mutual_fund",
        effective_date=date(2026, 12, 20),
        retrieved_at=archive2.retrieved_at,
        source_url=archive2.source_url,
        raw_source_archive_id=archive2.id,
        row_fingerprint="d" * 64,
        raw_value=second_nav,
        nav=Decimal(second_nav),
        currency="INR",
        parser_version="1",
        validation_state="parsed",
    )
    db.add_all([canonical_source, conflict_source])
    db.flush()
    canonical = NavObservation(
        scheme_id=scheme.id,
        provider_id=provider.id,
        effective_date=date(2026, 12, 20),
        nav=Decimal("12.3456"),
        currency="INR",
        source_url=archive1.source_url,
        retrieved_at=archive1.retrieved_at,
        raw_source_archive_id=archive1.id,
        source_observation_id=canonical_source.id,
        raw_value="12.3456",
        parser_version="1",
        quality_state="discrepancy",
        quality_reason="Incoming archived source conflicts with retained canonical value.",
    )
    case = NavReconciliationCase(
        scheme_id=scheme.id,
        effective_date=date(2026, 12, 20),
        dataset="mutual_fund",
        currency="INR",
        status="open",
    )
    db.add_all([canonical, case])
    db.flush()
    db.add(
        NavReconciliationEvent(
            case_id=case.id,
            source_observation_id=conflict_source.id,
            event_type="marked_discrepant",
            actor_type="service",
            actor_subject="ingestion_run:42",
            reason="Incoming archived source differs from canonical NAV.",
            idempotency_key="ingest-conflict-1",
        )
    )
    db.flush()
    extra_source = None
    if third_nav is not None:
        archive3 = RawSourceArchive(
            provider_code="AMFI_MF",
            dataset="mutual_fund",
            source_url="https://provider.example/nav.txt",
            retrieved_at=datetime(2026, 12, 22, tzinfo=timezone.utc),
            content_sha256="e" * 64,
            byte_size=102,
            storage_key="test/archive-3.txt",
            parser_version="1",
        )
        db.add(archive3)
        db.flush()
        extra_source = NavSourceObservation(
            scheme_id=scheme.id,
            provider_id=provider.id,
            provider_code=provider.code,
            dataset="mutual_fund",
            effective_date=date(2026, 12, 20),
            retrieved_at=archive3.retrieved_at,
            source_url=archive3.source_url,
            raw_source_archive_id=archive3.id,
            row_fingerprint="f" * 64,
            raw_value=third_nav,
            nav=Decimal(third_nav),
            currency="INR",
            parser_version="1",
            validation_state="parsed",
        )
        db.add(extra_source)
        db.flush()
        db.add(
            NavReconciliationEvent(
                case_id=case.id,
                source_observation_id=extra_source.id,
                event_type="marked_discrepant",
                actor_type="service",
                actor_subject="ingestion_run:43",
                reason="A second incoming archived source differs from canonical NAV.",
                idempotency_key="ingest-conflict-2",
            )
        )
    db.commit()
    return case.id, canonical.id, canonical_source.id, conflict_source.id, extra_source.id if extra_source else None


def review(db, case_id, candidate_id, action, key="review-request-0001", reason="Reviewed against the archived primary-source evidence."):
    return review_nav_candidate(
        db,
        case_id=case_id,
        source_observation_id=candidate_id,
        action=action,
        reviewer_id=REVIEWER_ID,
        reason=reason,
        idempotency_key=key,
    )


def test_accept_updates_canonical_projection_without_marking_verified(db_session):
    case_id, canonical_id, old_source_id, candidate_id, _ = seed_case(db_session)
    result = review(db_session, case_id, candidate_id, "accept")
    db_session.commit()

    canonical = db_session.get(NavObservation, canonical_id)
    case = db_session.get(NavReconciliationCase, case_id)
    events = db_session.scalars(
        select(NavReconciliationEvent).where(NavReconciliationEvent.case_id == case_id)
        .order_by(NavReconciliationEvent.id)
    ).all()

    assert Decimal(canonical.nav) == Decimal("12.9999")
    assert canonical.source_observation_id == candidate_id
    assert canonical.raw_payload_ref == "test/archive-2.txt"
    assert canonical.raw_source_archive_id == db_session.get(NavSourceObservation, candidate_id).raw_source_archive_id
    assert canonical.quality_state == "unverified"
    assert "does not independently establish" in canonical.quality_reason
    assert case.status == "resolved"
    assert [event.event_type for event in events][-3:] == ["superseded", "accepted", "case_closed"]
    assert events[-3].source_observation_id == old_source_id
    assert result["canonical_nav_updated"] is True
    assert result["case_status"] == "resolved"


def test_reject_preserves_canonical_value_and_closes_case(db_session):
    case_id, canonical_id, old_source_id, candidate_id, _ = seed_case(db_session)
    result = review(db_session, case_id, candidate_id, "reject", key="review-request-0002")
    db_session.commit()

    canonical = db_session.get(NavObservation, canonical_id)
    case = db_session.get(NavReconciliationCase, case_id)
    assert Decimal(canonical.nav) == Decimal("12.3456")
    assert canonical.source_observation_id == old_source_id
    assert canonical.quality_state == "unverified"
    assert case.status == "resolved"
    assert result["canonical_nav_updated"] is False


def test_accept_requires_other_pending_candidates_to_be_resolved(db_session):
    case_id, canonical_id, _, candidate_id, extra_id = seed_case(
        db_session, third_nav="13.1111"
    )
    with pytest.raises(ReconciliationConflict):
        review(db_session, case_id, candidate_id, "accept", key="review-request-0003")

    review(db_session, case_id, extra_id, "reject", key="review-request-0004")
    assert db_session.get(NavObservation, canonical_id).quality_state == "discrepancy"
    result = review(db_session, case_id, candidate_id, "accept", key="review-request-0005")
    db_session.commit()

    assert result["case_status"] == "resolved"
    assert Decimal(db_session.get(NavObservation, canonical_id).nav) == Decimal("12.9999")


def test_review_decision_is_idempotent_and_rejects_key_reuse(db_session):
    case_id, _, _, candidate_id, _ = seed_case(db_session)
    first = review(db_session, case_id, candidate_id, "reject", key="review-request-0006")
    db_session.commit()
    count = db_session.query(NavReconciliationEvent).count()

    replay = review(db_session, case_id, candidate_id, "reject", key="review-request-0006")
    assert replay["idempotent_replay"] is True
    assert replay["decision_event_id"] == first["decision_event_id"]
    assert db_session.query(NavReconciliationEvent).count() == count

    with pytest.raises(ReconciliationConflict):
        review(
            db_session,
            case_id,
            candidate_id,
            "accept",
            key="review-request-0006",
        )
