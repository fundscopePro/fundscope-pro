from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import DataQualityCheck, FundScheme, NavObservation, Provider
from app.services.nav_quality import run_nav_quality_checks


def make_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return Session(engine)


def seed_nav(db, *, effective_date=date(2026, 12, 18), nav="10.500000", raw="10.5000"):
    provider = Provider(code="AMFI_MF", name="AMFI MF", authority="primary", enabled=True)
    db.add(provider)
    db.flush()
    scheme = FundScheme(provider_id=provider.id, provider_scheme_code="10001",
                        name="Fund", fund_type="mutual_fund", active=True)
    db.add(scheme)
    db.flush()
    observation = NavObservation(
        scheme_id=scheme.id, provider_id=provider.id, effective_date=effective_date,
        nav=Decimal(nav), currency="INR", source_url="https://portal.amfiindia.com/spages/NAVAll.txt",
        raw_value=raw, parser_version="test", quality_state="unverified",
    )
    db.add(observation)
    db.commit()
    return observation


def test_quality_checks_pass_valid_nav_and_raw_value():
    with make_session() as db:
        seed_nav(db)
        summary = run_nav_quality_checks(
            db, provider_code="AMFI_MF",
            checked_at=datetime(2026, 12, 21, tzinfo=timezone.utc),
        )
        assert summary.checks_run == 3
        assert summary.passed == 3
        assert summary.failed == 0
        assert db.query(DataQualityCheck).count() == 3


def test_quality_checks_fail_raw_value_mismatch():
    with make_session() as db:
        seed_nav(db, raw="10.6000")
        summary = run_nav_quality_checks(
            db, provider_code="AMFI_MF",
            checked_at=datetime(2026, 12, 21, tzinfo=timezone.utc),
        )
        assert summary.failed == 1
        failed = db.scalar(select(DataQualityCheck).where(DataQualityCheck.status == "failed"))
        assert failed.check_type == "raw_value_consistency"


def test_quality_checks_warn_when_latest_nav_is_stale():
    with make_session() as db:
        seed_nav(db, effective_date=date(2026, 12, 1))
        summary = run_nav_quality_checks(
            db, provider_code="AMFI_MF",
            checked_at=datetime(2026, 12, 21, tzinfo=timezone.utc),
            stale_after_days=5,
        )
        assert summary.warnings == 1
        warning = db.scalar(select(DataQualityCheck).where(DataQualityCheck.status == "warning"))
        assert warning.check_type == "latest_nav_freshness"


def test_unknown_provider_is_rejected():
    with make_session() as db:
        try:
            run_nav_quality_checks(db, provider_code="UNKNOWN")
        except ValueError as exc:
            assert "Unknown provider_code" in str(exc)
        else:
            raise AssertionError("Unknown provider must be rejected")



def test_freshness_uses_india_calendar_date_before_utc_midnight():
    with make_session() as db:
        seed_nav(db, effective_date=date(2026, 12, 25))
        # 00:30 IST on Dec 25, while UTC is still Dec 24.
        summary = run_nav_quality_checks(
            db, provider_code="AMFI_MF",
            checked_at=datetime(2026, 12, 24, 19, 0, tzinfo=timezone.utc),
        )
        assert summary.passed == 3
        assert summary.failed == 0


def test_freshness_fails_for_future_dated_nav_in_india_calendar():
    with make_session() as db:
        seed_nav(db, effective_date=date(2026, 12, 26))
        # 23:59 IST on Dec 25.
        summary = run_nav_quality_checks(
            db, provider_code="AMFI_MF",
            checked_at=datetime(2026, 12, 25, 18, 29, tzinfo=timezone.utc),
        )
        assert summary.failed == 1
        failed = db.scalar(select(DataQualityCheck).where(DataQualityCheck.status == "failed"))
        assert failed.check_type == "latest_nav_freshness"
        assert "future-dated" in failed.message
