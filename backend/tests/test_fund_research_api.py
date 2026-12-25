from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import main
from app.db import Base
from app.models import (
    FundScheme,
    NavObservation,
    Provider,
    RawSourceArchive,
    SchemeIdentifier,
    SchemeMetadataSnapshot,
)


@pytest.fixture
def fund_api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    def session_local():
        return Session(engine)

    original_session_local = main.SessionLocal
    main.SessionLocal = session_local
    with Session(engine) as db:
        provider = Provider(
            code="AMFI_MF",
            name="AMFI Mutual Fund NAV",
            authority="primary",
            terms_url="https://www.amfiindia.com/",
            enabled=True,
        )
        db.add(provider)
        db.flush()

        scheme = FundScheme(
            provider_id=provider.id,
            provider_scheme_code="100001",
            name="Example Equity Fund - Direct Plan - Growth",
            fund_type="mutual_fund",
            plan="Direct Plan",
            option="Growth",
            category="Equity - Large Cap",
            active=True,
        )
        db.add(scheme)
        db.flush()

        archive = RawSourceArchive(
            provider_code="AMFI_MF",
            dataset="nav",
            source_url="https://portal.amfiindia.com/spages/NAVAll.txt",
            content_sha256="a" * 64,
            byte_size=100,
            storage_key="amfi_mf/nav/test.raw",
            parser_version="test",
        )
        db.add(archive)
        db.flush()

        db.add_all([
            SchemeIdentifier(
                scheme_id=scheme.id,
                identifier_type="ISIN",
                identifier_value="INF000A01000",
                valid_from=date(2026, 12, 18),
            ),
            SchemeMetadataSnapshot(
                scheme_id=scheme.id,
                raw_source_archive_id=archive.id,
                effective_date=date(2026, 12, 18),
                captured_at=datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc),
                name=scheme.name,
                plan=scheme.plan,
                option=scheme.option,
                category=scheme.category,
            ),
            NavObservation(
                scheme_id=scheme.id,
                provider_id=provider.id,
                effective_date=date(2026, 12, 18),
                nav=Decimal("12.345600"),
                currency="INR",
                source_url="https://portal.amfiindia.com/spages/NAVAll.txt",
                retrieved_at=datetime(2026, 12, 18, 13, 0, tzinfo=timezone.utc),
                raw_value="12.3456",
                raw_payload_ref=archive.storage_key,
                raw_source_archive_id=archive.id,
                parser_version="test",
                quality_state="unverified",
                quality_reason="Independent reconciliation has not been performed.",
            ),
        ])
        db.commit()
        scheme_id = scheme.id

    try:
        yield TestClient(main.app), scheme_id
    finally:
        main.SessionLocal = original_session_local
        engine.dispose()


def test_search_schemes_supports_filters_and_bounded_pagination(fund_api):
    client, scheme_id = fund_api
    response = client.get(
        "/api/v1/schemes/search",
        params={"q": "equity", "fund_type": "mutual_fund", "limit": 10},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["limit"] == 10
    assert payload["items"][0]["id"] == scheme_id
    assert payload["items"][0]["category"] == "Equity - Large Cap"


def test_search_schemes_matches_effective_dated_identifier(fund_api):
    client, scheme_id = fund_api
    response = client.get("/api/v1/schemes/search", params={"q": "INF000A01000"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["id"] == scheme_id


def test_search_schemes_matches_provider_scheme_code(fund_api):
    client, scheme_id = fund_api
    response = client.get("/api/v1/schemes/search", params={"q": "100001"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["id"] == scheme_id


def test_scheme_detail_returns_source_identifiers_and_metadata_history(fund_api):
    client, scheme_id = fund_api
    response = client.get(f"/api/v1/schemes/{scheme_id}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["source"]["provider_code"] == "AMFI_MF"
    assert payload["identifiers"][0]["value"] == "INF000A01000"
    assert payload["metadata_history"][0]["effective_date"] == "2026-12-18"


def test_nav_history_returns_source_and_quality_provenance(fund_api):
    client, scheme_id = fund_api
    response = client.get(f"/api/v1/schemes/{scheme_id}/nav")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 1
    assert payload["items"][0]["nav"] == "12.345600"
    assert payload["items"][0]["quality_state"] == "unverified"
    assert payload["items"][0]["source_url"].startswith("https://portal.amfiindia.com/")
    assert payload["items"][0]["source_archive"]["sha256"] == "a" * 64
    assert payload["items"][0]["source_archive"]["byte_size"] == 100
    assert "storage_key" not in payload["items"][0]["source_archive"]


def test_transparency_endpoint_never_promotes_unverified_nav_to_verified(fund_api):
    client, scheme_id = fund_api
    response = client.get(f"/api/v1/schemes/{scheme_id}/transparency")
    assert response.status_code == 200
    payload = response.json()
    assert payload["nav"]["quality_state"] == "unverified"
    assert payload["nav"]["freshness_assessment"] == "not_assessed"
    assert payload["trust_policy"]["verified_requires_primary_source_validation"] is True
    assert payload["trust_policy"]["cross_checked_requires_independent_source"] is True
    assert payload["coverage"]["nav_observations"] == 1


def test_scheme_endpoints_return_404_for_unknown_scheme(fund_api):
    client, _ = fund_api
    assert client.get("/api/v1/schemes/99999").status_code == 404
    assert client.get("/api/v1/schemes/99999/nav").status_code == 404
    assert client.get("/api/v1/schemes/99999/transparency").status_code == 404

def test_source_registry_reports_only_official_amfi_feeds_and_observed_status(fund_api):
    client, _ = fund_api
    response = client.get("/api/v1/sources")
    assert response.status_code == 200
    sources = {item["code"]: item for item in response.json()}
    assert set(sources) == {"AMFI_MF", "AMFI_SIF"}
    assert sources["AMFI_MF"]["configured"] is True
    assert sources["AMFI_MF"]["status"] == "not_ingested"
    assert sources["AMFI_SIF"]["configured"] is False
    assert sources["AMFI_SIF"]["status"] == "not_ingested"
    assert sources["AMFI_MF"]["usage_terms_status"] == "review_required"
    assert sources["AMFI_SIF"]["usage_terms_status"] == "review_required"


def test_transparency_overview_aggregates_coverage_without_claiming_freshness(fund_api):
    client, _ = fund_api
    response = client.get("/api/v1/transparency/overview")
    assert response.status_code == 200
    payload = response.json()
    assert payload["coverage"]["active_schemes"] == 1
    assert payload["coverage"]["nav_observations"] == 1
    assert payload["coverage"]["nav_quality_states"] == {"unverified": 1}
    assert payload["latest_data"]["freshness_assessment"] == "not_assessed"
    assert payload["ingestion_runs"]["recent"] == []
    assert payload["trust_policy"]["verified_requires_primary_source_validation"] is True
    assert payload["trust_policy"]["cross_checked_requires_independent_source"] is True
    assert payload["trust_policy"]["raw_archive_objects_are_private"] is True

