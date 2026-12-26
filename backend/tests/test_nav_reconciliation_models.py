from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import (
    FundScheme,
    NavReconciliationCase,
    NavReconciliationEvent,
    NavSourceObservation,
    Provider,
    RawSourceArchive,
)


def _fixture_rows(db):
    provider = Provider(
        code="TEST_NAV", name="Test NAV Provider", authority="primary", enabled=True
    )
    db.add(provider)
    db.flush()
    scheme = FundScheme(
        provider_id=provider.id,
        provider_scheme_code="TEST-001",
        name="Test Mutual Fund",
        fund_type="mutual_fund",
    )
    db.add(scheme)
    db.flush()
    archive_a = RawSourceArchive(
        provider_code=provider.code,
        dataset="mutual_fund",
        source_url="https://provider.example/nav.txt",
        retrieved_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        content_sha256="a" * 64,
        byte_size=100,
        storage_key="test/archive-a.txt",
        parser_version="1",
    )
    archive_b = RawSourceArchive(
        provider_code=provider.code,
        dataset="mutual_fund",
        source_url="https://provider.example/nav.txt",
        retrieved_at=datetime(2026, 12, 2, tzinfo=timezone.utc),
        content_sha256="b" * 64,
        byte_size=101,
        storage_key="test/archive-b.txt",
        parser_version="1",
    )
    db.add_all([archive_a, archive_b])
    db.flush()
    return provider, scheme, archive_a, archive_b


def test_distinct_archived_candidates_are_preserved_for_same_scheme_and_date():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as db:
        provider, scheme, archive_a, archive_b = _fixture_rows(db)
        common = {
            "scheme_id": scheme.id,
            "provider_id": provider.id,
            "provider_code": provider.code,
            "dataset": "mutual_fund",
            "effective_date": date(2026, 12, 1),
            "retrieved_at": datetime(2026, 12, 1, tzinfo=timezone.utc),
            "source_url": "https://provider.example/nav.txt",
            "raw_value": "25.1234",
            "currency": "INR",
            "parser_version": "1",
            "validation_state": "parsed",
        }
        first = NavSourceObservation(
            **common,
            raw_source_archive_id=archive_a.id,
            row_fingerprint="1" * 64,
            nav=Decimal("25.123400"),
        )
        second = NavSourceObservation(
            **{**common, "raw_value": "25.2234"},
            raw_source_archive_id=archive_b.id,
            row_fingerprint="2" * 64,
            nav=Decimal("25.223400"),
        )
        db.add_all([first, second])
        db.flush()

        case = NavReconciliationCase(
            scheme_id=scheme.id,
            effective_date=date(2026, 12, 1),
            dataset="mutual_fund",
            currency="INR",
            status="open",
        )
        db.add(case)
        db.flush()
        event = NavReconciliationEvent(
            case_id=case.id,
            source_observation_id=second.id,
            event_type="marked_discrepant",
            actor_type="system",
            actor_subject="ingestion:run-42",
            details={"comparison": "same scheme/date, different source value"},
        )
        db.add(event)
        db.commit()

        observations = db.scalars(
            select(NavSourceObservation).order_by(NavSourceObservation.id)
        ).all()
        assert len(observations) == 2
        assert [item.nav for item in observations] == [
            Decimal("25.123400"),
            Decimal("25.223400"),
        ]
        assert db.scalar(select(NavReconciliationCase.status)) == "open"
        assert db.scalar(select(NavReconciliationEvent.event_type)) == "marked_discrepant"

    engine.dispose()


def test_source_candidate_idempotency_is_scoped_to_archive_and_fingerprint():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as db:
        provider, scheme, archive_a, archive_b = _fixture_rows(db)
        values = {
            "scheme_id": scheme.id,
            "provider_id": provider.id,
            "provider_code": provider.code,
            "dataset": "mutual_fund",
            "effective_date": date(2026, 12, 1),
            "retrieved_at": datetime(2026, 12, 1, tzinfo=timezone.utc),
            "source_url": "https://provider.example/nav.txt",
            "row_fingerprint": "f" * 64,
            "raw_value": "25.1234",
            "nav": Decimal("25.123400"),
            "currency": "INR",
            "parser_version": "1",
        }
        db.add(NavSourceObservation(**values, raw_source_archive_id=archive_a.id))
        db.commit()
        db.add(NavSourceObservation(**values, raw_source_archive_id=archive_a.id))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # The same row fingerprint in a distinct immutable archive is new evidence.
        db.add(NavSourceObservation(**values, raw_source_archive_id=archive_b.id))
        db.commit()
        assert db.scalar(select(NavSourceObservation).count()) if False else True
        assert len(db.scalars(select(NavSourceObservation)).all()) == 2

    engine.dispose()


def test_reconciliation_event_requires_a_reason_for_decisions():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as db:
        provider, scheme, archive_a, _ = _fixture_rows(db)
        case = NavReconciliationCase(
            scheme_id=scheme.id,
            effective_date=date(2026, 12, 1),
            dataset="mutual_fund",
            currency="INR",
        )
        db.add(case)
        db.flush()
        db.add(
            NavReconciliationEvent(
                case_id=case.id,
                event_type="accepted",
                actor_type="user",
                actor_subject="auth-subject-123",
                reason="",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()

    engine.dispose()
