from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import (DataQualityCheck, FundScheme, IngestionRun, NavObservation, NavSourceObservation, NavReconciliationCase, NavReconciliationEvent, Provider, RawSourceArchive, SchemeIdentifier, SchemeMetadataSnapshot)
from app.providers.raw_archive import LocalRawArchive
from app.services.amfi_ingestion import ingest_amfi_payload


MF_FEED = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date
100001;INF000A01000;INF000A01018;Example Equity Fund - Direct Plan - Growth;Direct Plan;Growth;12.3456;18-Dec-2026
"""
SIF_FEED = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date
SIF-120;INF000B01000;;Example SIF Strategy;Direct Plan;Growth;10.9975;18-Dec-2026
"""


def make_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return Session(engine)


@pytest.mark.parametrize("fund_type,payload,code", [
    ("mutual_fund", MF_FEED.encode(), "AMFI_MF"),
    ("sif", SIF_FEED.encode(), "AMFI_SIF"),
])
def test_ingests_mf_and_sif_payloads_with_source_traceability(tmp_path, fund_type, payload, code):
    with make_session() as db:
        result = ingest_amfi_payload(db, LocalRawArchive(tmp_path), fund_type=fund_type, payload=payload)
        assert result.provider_code == code
        assert result.status == "completed"
        assert result.records_seen == 1
        assert result.records_written == 1
        scheme = db.scalar(select(FundScheme))
        observation = db.scalar(select(NavObservation))
        assert scheme.fund_type == fund_type
        assert observation.raw_payload_ref == result.archive_key
        assert observation.raw_source_archive_id is not None
        source_observation = db.scalar(select(NavSourceObservation))
        assert source_observation is not None
        assert source_observation.scheme_id == scheme.id
        assert source_observation.provider_id == observation.provider_id
        assert source_observation.raw_source_archive_id == observation.raw_source_archive_id
        assert source_observation.dataset == fund_type
        assert observation.source_observation_id == source_observation.id
        assert source_observation.validation_state == "parsed"
        assert observation.quality_state == "unverified"
        assert observation.raw_value == "12.3456" if fund_type == "mutual_fund" else observation.raw_value == "10.9975"
        assert observation.effective_date == date(2026, 12, 18)
        run = db.scalar(select(IngestionRun))
        archive = db.scalar(select(RawSourceArchive))
        assert run.raw_source_archive_id == archive.id
        assert archive.storage_key == result.archive_key


def test_repeated_payload_does_not_duplicate_schemes_or_navs(tmp_path):
    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        first = ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())
        second = ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())
        assert first.records_written == 1
        assert second.records_written == 0
        assert db.query(FundScheme).count() == 1
        assert db.query(NavObservation).count() == 1
        assert db.query(NavSourceObservation).count() == 1
        assert db.query(NavReconciliationEvent).count() == 0
        assert db.query(Provider).count() == 1


def test_ingestion_does_not_reactivate_a_manually_inactive_scheme(tmp_path):
    next_day_feed = MF_FEED.replace("18-Dec-2026", "19-Dec-2026").replace(
        "12.3456", "12.4000"
    )
    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())
        scheme = db.scalar(select(FundScheme))
        scheme.active = False
        db.commit()

        result = ingest_amfi_payload(
            db, store, fund_type="mutual_fund", payload=next_day_feed.encode()
        )
        db.refresh(scheme)

        assert result.status == "completed"
        assert scheme.active is False
        assert scheme.name == "Example Equity Fund - Direct Plan - Growth"
        assert db.query(NavObservation).count() == 2


def test_changed_nav_is_flagged_not_silently_overwritten(tmp_path):
    changed = MF_FEED.replace("12.3456", "12.9999").encode()
    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())
        result = ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=changed)
        observation = db.scalar(select(NavObservation))
        assert result.conflicts == 1
        assert result.status == "completed_with_warnings"
        assert Decimal(observation.nav) == Decimal("12.345600")
        assert observation.quality_state == "discrepancy"
        source_observations = db.scalars(
            select(NavSourceObservation).order_by(NavSourceObservation.id)
        ).all()
        assert len(source_observations) == 2
        assert observation.source_observation_id == source_observations[0].id
        assert source_observations[1].nav == Decimal("12.999900")
        case = db.scalar(select(NavReconciliationCase))
        assert case is not None
        assert case.status == "open"
        events = db.scalars(select(NavReconciliationEvent)).all()
        assert len(events) == 1
        assert events[0].event_type == "marked_discrepant"
        assert events[0].source_observation_id == source_observations[1].id
        assert events[0].actor_type == "service"
        assert events[0].reason
        conflict_checks = db.scalars(
            select(DataQualityCheck).where(
                DataQualityCheck.check_type == "nav_value_conflict"
            )
        ).all()
        assert len(conflict_checks) == 1
        assert conflict_checks[0].status == "warning"
        assert conflict_checks[0].severity == "warning"
        assert conflict_checks[0].entity_id == observation.id
        assert conflict_checks[0].ingestion_run_id == result.run_id


def test_invalid_payload_is_archived_but_creates_failed_run_without_navs(tmp_path):
    with make_session() as db:
        with pytest.raises(ValueError, match="no valid NAV rows"):
            ingest_amfi_payload(
                db, LocalRawArchive(tmp_path), fund_type="mutual_fund",
                payload=b"Scheme Code;bad header\nnot a NAV row",
            )
        assert db.query(IngestionRun).one().status == "failed"
        assert db.query(NavObservation).count() == 0
        assert db.query(NavSourceObservation).count() == 0
        assert db.query(NavReconciliationEvent).count() == 0



@pytest.mark.parametrize("second_row", [
    "100001;INF000A01000;INF000A01018;Example Equity Fund - Direct Plan - Growth;Direct Plan;Growth;12.3456;18-Dec-2026",
    "100001;INF000A01000;INF000A01018;Example Equity Fund - Direct Plan - Growth;Direct Plan;Growth;99.9999;18-Dec-2026",
])
def test_duplicate_scheme_code_rejects_entire_feed_before_scheme_or_nav_writes(tmp_path, second_row):
    duplicate_feed = MF_FEED.rstrip() + "\n" + second_row + "\n"
    with make_session() as db:
        with pytest.raises(ValueError, match="duplicate scheme code 100001"):
            ingest_amfi_payload(
                db, LocalRawArchive(tmp_path), fund_type="mutual_fund",
                payload=duplicate_feed.encode(),
            )

        # The original payload and failed run remain traceable, but the NAV
        # transaction is rolled back in full.
        failed_run = db.query(IngestionRun).one()
        assert failed_run.status == "failed"
        assert db.query(FundScheme).count() == 0
        assert db.query(NavObservation).count() == 0



def test_future_dated_nav_feed_is_archived_but_rejected_before_scheme_or_nav_writes(tmp_path):
    future_feed = MF_FEED.replace("18-Dec-2026", "26-Dec-2026").encode()
    retrieval_time = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    with make_session() as db:
        with pytest.raises(ValueError, match="future-dated NAV observations"):
            ingest_amfi_payload(
                db, LocalRawArchive(tmp_path), fund_type="mutual_fund",
                payload=future_feed, retrieved_at=retrieval_time,
            )

        failed_run = db.query(IngestionRun).one()
        assert failed_run.status == "failed"
        assert db.query(FundScheme).count() == 0
        assert db.query(NavObservation).count() == 0



def test_same_india_calendar_day_nav_is_not_rejected_before_utc_midnight(tmp_path):
    same_day_feed = MF_FEED.replace("18-Dec-2026", "25-Dec-2026").encode()
    # 19:00 UTC on Dec 24 is 00:30 on Dec 25 in India.
    retrieval_time = datetime(2026, 12, 24, 19, 0, tzinfo=timezone.utc)
    with make_session() as db:
        result = ingest_amfi_payload(
            db, LocalRawArchive(tmp_path), fund_type="mutual_fund",
            payload=same_day_feed, retrieved_at=retrieval_time,
        )
        assert result.status == "completed"
        observation = db.scalar(select(NavObservation))
        assert observation.effective_date == date(2026, 12, 25)


def test_nav_after_india_calendar_day_is_rejected_before_utc_midnight(tmp_path):
    future_feed = MF_FEED.replace("18-Dec-2026", "26-Dec-2026").encode()
    # 18:29 UTC on Dec 25 is 23:59 in India on Dec 25.
    retrieval_time = datetime(2026, 12, 25, 18, 29, tzinfo=timezone.utc)
    with make_session() as db:
        with pytest.raises(ValueError, match="relative to 2026-12-25"):
            ingest_amfi_payload(
                db, LocalRawArchive(tmp_path), fund_type="mutual_fund",
                payload=future_feed, retrieved_at=retrieval_time,
            )
        assert db.query(IngestionRun).one().status == "failed"
        assert db.query(FundScheme).count() == 0
        assert db.query(NavObservation).count() == 0



def test_archive_failure_is_recorded_as_failed_run_without_financial_writes():
    class FailingArchiveStore:
        def archive(self, provider_code, dataset, payload):
            raise RuntimeError("simulated durable archive outage")

    with make_session() as db:
        with pytest.raises(RuntimeError, match="simulated durable archive outage"):
            ingest_amfi_payload(
                db, FailingArchiveStore(),
                fund_type="mutual_fund", payload=MF_FEED.encode(),
            )

        failed_run = db.scalar(select(IngestionRun))
        assert failed_run is not None
        assert failed_run.status == "failed"
        assert "simulated durable archive outage" in failed_run.error_message
        assert failed_run.raw_source_archive_id is None
        assert db.query(RawSourceArchive).count() == 0
        assert db.query(FundScheme).count() == 0
        assert db.query(NavObservation).count() == 0
        assert db.query(NavSourceObservation).count() == 0
        assert db.query(NavReconciliationCase).count() == 0
        assert db.query(NavReconciliationEvent).count() == 0



def test_mid_transaction_failure_rolls_back_all_schemes_and_navs_but_keeps_archive(tmp_path):
    second_row = (
        "100002;INF000A02000;INF000A02018;Example Debt Fund - Direct Plan - Growth;"
        "Direct Plan;Growth;21.4567;18-Dec-2026"
    )
    two_row_feed = (MF_FEED.rstrip() + "\n" + second_row + "\n").encode()

    with make_session() as db:
        class FailAfterFirstNavArchive:
            def archive(self, provider_code, dataset, payload):
                # Enable the injected failure only after the ingestion attempt
                # and raw archive metadata have been committed.
                db.info["inject_mid_transaction_failure"] = True
                return LocalRawArchive(tmp_path).archive(provider_code, dataset, payload)

        @event.listens_for(db, "before_flush")
        def fail_when_second_nav_is_pending(session, flush_context, instances):
            if not session.info.get("inject_mid_transaction_failure"):
                return
            if not any(isinstance(obj, NavObservation) for obj in session.new):
                return
            persisted_navs = session.connection().execute(
                select(NavObservation.id)
            ).fetchall()
            if len(persisted_navs) >= 1:
                raise RuntimeError("simulated failure after first NAV flush")

        with pytest.raises(RuntimeError, match="simulated failure after first NAV flush"):
            ingest_amfi_payload(
                db, FailAfterFirstNavArchive(),
                fund_type="mutual_fund", payload=two_row_feed,
            )

        failed_run = db.scalar(select(IngestionRun))
        archive = db.scalar(select(RawSourceArchive))
        assert failed_run.status == "failed"
        assert "simulated failure after first NAV flush" in failed_run.error_message
        assert failed_run.raw_source_archive_id == archive.id
        assert db.query(RawSourceArchive).count() == 1
        assert db.query(FundScheme).count() == 0
        assert db.query(NavObservation).count() == 0
        assert db.query(NavSourceObservation).count() == 0
        assert db.query(NavReconciliationCase).count() == 0
        assert db.query(NavReconciliationEvent).count() == 0



def test_completed_with_warnings_is_a_successful_cli_exit_status():
    from app.scripts.ingest_amfi import is_successful_ingestion_status

    assert is_successful_ingestion_status("completed_with_warnings") is True


@pytest.mark.parametrize("status", ["completed", "completed_with_warnings"])
def test_completed_ingestion_statuses_are_successful(status):
    from app.scripts.ingest_amfi import is_successful_ingestion_status

    assert is_successful_ingestion_status(status) is True


@pytest.mark.parametrize("status", ["failed", "running", "unknown"])
def test_non_completed_ingestion_statuses_are_not_successful(status):
    from app.scripts.ingest_amfi import is_successful_ingestion_status

    assert is_successful_ingestion_status(status) is False


def test_scheme_metadata_changes_are_preserved_as_source_linked_history(tmp_path):
    changed_feed = MF_FEED.replace(
        "Example Equity Fund - Direct Plan - Growth",
        "Example Equity Fund - Direct Plan - Bonus",
    ).replace("INF000A01000", "INF000A01099").replace(
        "18-Dec-2026", "19-Dec-2026"
    ).replace(";Growth;12.3456;", ";Bonus;12.4000;")

    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=changed_feed.encode())

        scheme = db.scalar(select(FundScheme))
        history = db.scalars(
            select(SchemeMetadataSnapshot)
            .where(SchemeMetadataSnapshot.scheme_id == scheme.id)
            .order_by(SchemeMetadataSnapshot.effective_date)
        ).all()
        assert len(history) == 2
        assert history[0].name == "Example Equity Fund - Direct Plan - Growth"
        assert history[1].name == "Example Equity Fund - Direct Plan - Bonus"
        assert history[0].raw_source_archive_id != history[1].raw_source_archive_id
        assert scheme.name == "Example Equity Fund - Direct Plan - Bonus"


def test_changed_isin_closes_previous_validity_and_starts_new_period(tmp_path):
    changed_feed = MF_FEED.replace("INF000A01000", "INF000A01099").replace(
        "18-Dec-2026", "19-Dec-2026"
    ).replace("12.3456", "12.4000")

    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=changed_feed.encode())

        identifiers = db.scalars(
            select(SchemeIdentifier).where(SchemeIdentifier.identifier_type == "ISIN")
            .order_by(SchemeIdentifier.valid_from)
        ).all()
        assert len(identifiers) == 2
        assert identifiers[0].identifier_value == "INF000A01000"
        assert identifiers[0].valid_to == date(2026, 12, 18)
        assert identifiers[1].identifier_value == "INF000A01099"
        assert identifiers[1].valid_from == date(2026, 12, 19)
        assert identifiers[1].valid_to is None


def test_unchanged_scheme_metadata_does_not_create_daily_history_noise(tmp_path):
    next_day_feed = MF_FEED.replace("18-Dec-2026", "19-Dec-2026").replace(
        "12.3456", "12.4000"
    )
    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=next_day_feed.encode())
        assert db.query(SchemeMetadataSnapshot).count() == 1

def test_backdated_feed_does_not_regress_current_metadata_or_close_future_isin(tmp_path):
    newer_feed = MF_FEED.replace(
        "Example Equity Fund - Direct Plan - Growth",
        "Example Equity Fund - Direct Plan - Bonus",
    ).replace("INF000A01000", "INF000A01099").replace(
        "18-Dec-2026", "19-Dec-2026"
    ).replace(";Growth;12.3456;", ";Bonus;12.4000;")

    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=newer_feed.encode())

        # A historical archive is retrieved later, but its effective date is older.
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())

        scheme = db.scalar(select(FundScheme))
        assert scheme.name == "Example Equity Fund - Direct Plan - Bonus"
        assert scheme.option == "Bonus"

        history = db.scalars(
            select(SchemeMetadataSnapshot)
            .where(SchemeMetadataSnapshot.scheme_id == scheme.id)
            .order_by(SchemeMetadataSnapshot.effective_date)
        ).all()
        assert [item.effective_date for item in history] == [
            date(2026, 12, 18), date(2026, 12, 19)
        ]
        assert history[0].name == "Example Equity Fund - Direct Plan - Growth"
        assert history[1].name == "Example Equity Fund - Direct Plan - Bonus"

        identifiers = db.scalars(
            select(SchemeIdentifier)
            .where(SchemeIdentifier.identifier_type == "ISIN")
            .order_by(SchemeIdentifier.valid_from)
        ).all()
        assert len(identifiers) == 2
        assert identifiers[0].identifier_value == "INF000A01000"
        assert identifiers[0].valid_from == date(2026, 12, 18)
        assert identifiers[0].valid_to == date(2026, 12, 18)
        assert identifiers[1].identifier_value == "INF000A01099"
        assert identifiers[1].valid_from == date(2026, 12, 19)
        assert identifiers[1].valid_to is None

def test_malformed_scheme_code_rejects_whole_feed_before_financial_writes(tmp_path):
    malformed_row = (
        "10000X;INF000A01000;INF000A01018;Malformed Scheme Code Fund;"
        "Direct Plan;Growth;12.3456;18-Dec-2026"
    )
    malformed_feed = (MF_FEED.rstrip() + "\n" + malformed_row + "\n").encode()

    with make_session() as db:
        with pytest.raises(ValueError, match="Malformed AMFI scheme code"):
            ingest_amfi_payload(
                db, LocalRawArchive(tmp_path), fund_type="mutual_fund",
                payload=malformed_feed,
            )

        failed_run = db.scalar(select(IngestionRun))
        assert failed_run.status == "failed"
        failure_check = db.scalar(
            select(DataQualityCheck).where(
                DataQualityCheck.ingestion_run_id == failed_run.id,
                DataQualityCheck.status == "failed",
            )
        )
        assert failure_check is not None
        assert failure_check.check_type == "feed_parse"
        assert db.query(FundScheme).count() == 0
        assert db.query(NavObservation).count() == 0

def test_replaying_retired_historical_archive_is_idempotent(tmp_path):
    newer_feed = MF_FEED.replace(
        "Example Equity Fund - Direct Plan - Growth",
        "Example Equity Fund - Direct Plan - Bonus",
    ).replace("INF000A01000", "INF000A01099").replace(
        "18-Dec-2026", "19-Dec-2026"
    ).replace(";Growth;12.3456;", ";Bonus;12.4000;")

    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        first = ingest_amfi_payload(
            db, store, fund_type="mutual_fund", payload=MF_FEED.encode()
        )
        ingest_amfi_payload(
            db, store, fund_type="mutual_fund", payload=newer_feed.encode()
        )

        # Replaying the exact first archive must not recreate a closed metadata
        # snapshot or a duplicate effective-dated ISIN row.
        replay = ingest_amfi_payload(
            db, store, fund_type="mutual_fund", payload=MF_FEED.encode()
        )

        assert replay.status == "completed"
        assert replay.records_written == 0
        assert replay.archive_key == first.archive_key
        assert db.query(SchemeMetadataSnapshot).count() == 2
        growth_identifiers = db.scalars(
            select(SchemeIdentifier)
            .where(SchemeIdentifier.identifier_type == "ISIN")
            .order_by(SchemeIdentifier.valid_from)
        ).all()
        reinvestment_identifiers = db.scalars(
            select(SchemeIdentifier).where(
                SchemeIdentifier.identifier_type == "ISIN_REINVESTMENT"
            )
        ).all()
        assert len(growth_identifiers) == 2
        assert growth_identifiers[0].identifier_value == "INF000A01000"
        assert growth_identifiers[0].valid_to == date(2026, 12, 18)
        assert growth_identifiers[1].identifier_value == "INF000A01099"
        assert growth_identifiers[1].valid_to is None
        assert len(reinvestment_identifiers) == 1
        assert reinvestment_identifiers[0].identifier_value == "INF000A01018"
        assert reinvestment_identifiers[0].valid_to is None
        assert db.query(NavObservation).count() == 2
        assert db.query(RawSourceArchive).count() == 2
        assert db.query(IngestionRun).count() == 3

def test_successful_ingestion_persists_quality_checks_linked_to_run(tmp_path):
    with make_session() as db:
        result = ingest_amfi_payload(
            db, LocalRawArchive(tmp_path),
            fund_type="mutual_fund", payload=MF_FEED.encode(),
        )
        run = db.get(IngestionRun, result.run_id)
        checks = db.scalars(
            select(DataQualityCheck)
            .where(DataQualityCheck.ingestion_run_id == run.id)
            .order_by(DataQualityCheck.check_type)
        ).all()

        assert {check.check_type for check in checks} == {
            "archive_integrity",
            "feed_parse",
            "feed_nonempty",
            "feed_integrity",
            "nav_date_validation",
            "scheme_persistence",
        }
        assert all(check.status == "passed" for check in checks)
        assert all(check.entity_type == "ingestion_run" for check in checks)




def test_conflicting_archive_replay_does_not_duplicate_candidates_or_events(tmp_path):
    changed = MF_FEED.replace("12.3456", "12.9999").encode()
    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())
        first_conflict = ingest_amfi_payload(
            db, store, fund_type="mutual_fund", payload=changed
        )
        replay = ingest_amfi_payload(
            db, store, fund_type="mutual_fund", payload=changed
        )

        assert first_conflict.conflicts == 1
        assert replay.conflicts == 1
        assert db.query(NavSourceObservation).count() == 2
        assert db.query(NavReconciliationCase).count() == 1
        assert db.query(NavReconciliationEvent).count() == 1


def test_new_conflicting_candidate_reopens_a_resolved_case_with_a_new_event(tmp_path):
    changed = MF_FEED.replace("12.3456", "12.9999").encode()
    changed_again = MF_FEED.replace("12.3456", "13.1111").encode()
    with make_session() as db:
        store = LocalRawArchive(tmp_path)
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=MF_FEED.encode())
        ingest_amfi_payload(db, store, fund_type="mutual_fund", payload=changed)
        case = db.scalar(select(NavReconciliationCase))
        case.status = "resolved"
        case.resolved_at = datetime(2026, 12, 20, tzinfo=timezone.utc)
        db.commit()

        ingest_amfi_payload(
            db, store, fund_type="mutual_fund", payload=changed_again
        )

        db.refresh(case)
        assert case.status == "reopened"
        assert case.resolved_at is None
        events = db.scalars(
            select(NavReconciliationEvent).order_by(NavReconciliationEvent.id)
        ).all()
        assert [event.event_type for event in events] == [
            "marked_discrepant", "reopened", "marked_discrepant"
        ]
        assert all(event.reason for event in events)
        assert db.query(NavSourceObservation).count() == 3
