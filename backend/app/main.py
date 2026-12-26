from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import SQLAlchemyError
from app.auth import get_current_user
from app.authorization import get_active_platform_roles
from app.db import SessionLocal, engine, settings
from app.models import DataQualityCheck, FundScheme, IngestionRun, NavObservation, Provider, RawSourceArchive, SchemeIdentifier, SchemeMetadataSnapshot
from app.providers.archive_factory import build_raw_archive
from app.providers.supabase_archive import SupabaseStorageArchive, ArchiveError


app = FastAPI(
    title="Fundscope Pro API",
    version="1.0.0",
    description="Source-traceable Indian mutual fund and SIF intelligence API.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in settings.cors_origins.split(",") if x.strip()],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.get("/health", tags=["operations"])
def health() -> dict[str, str]:
    """Liveness only: confirms the API process responds."""
    return {"status": "ok", "environment": settings.app_env}


@app.get("/readyz", tags=["operations"])
def readiness():
    """Readiness: confirms database and, in production, private raw storage access."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "dependency": "database"},
        )

    if settings.app_env.lower() != "production":
        return {"status": "ready", "database": "reachable", "storage": "not_required"}

    archive_store = None
    try:
        archive_store = build_raw_archive(settings)
        if not isinstance(archive_store, SupabaseStorageArchive):
            raise RuntimeError("Production storage adapter is not Supabase Storage")
        archive_store.check_bucket()
    except Exception:
        # Do not return exception details: they may contain sensitive endpoint data.
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "dependency": "supabase_storage"},
        )
    finally:
        if archive_store is not None:
            archive_store.close()

    return {
        "status": "ready",
        "database": "reachable",
        "storage": "reachable",
    }


@app.get("/api/v1", tags=["operations"])
def api_root() -> dict[str, str]:
    return {"service": "Fundscope Pro API", "version": "v1"}


@app.get("/api/v1/auth/me", tags=["authentication"])
def auth_me(current_user: dict = Depends(get_current_user)) -> dict:
    """Return the minimal identity verified by Supabase Auth for the current bearer token."""
    with SessionLocal() as db:
        roles = get_active_platform_roles(db, current_user["id"])
    return {"user": current_user, "roles": roles}


@app.get("/api/v1/sources", tags=["data"])
def list_sources() -> list[dict]:
    """List only configured first-party data providers and their observed state."""
    source_registry = [
        {
            "code": "AMFI_MF",
            "name": "AMFI Mutual Fund NAV",
            "role": "primary",
            "dataset": "mutual_fund",
            "source_url": "https://portal.amfiindia.com/spages/NAVAll.txt",
            "usage_terms_status": "review_required",
        },
        {
            "code": "AMFI_SIF",
            "name": "AMFI SIF NAV",
            "role": "primary",
            "dataset": "sif",
            "source_url": "https://portal.amfiindia.com/spages/SIF_NAVAll.txt",
            "usage_terms_status": "review_required",
        },
    ]
    with SessionLocal() as db:
        providers = {
            provider.code: provider
            for provider in db.scalars(select(Provider)).all()
        }
        sources = []
        for source in source_registry:
            provider = providers.get(source["code"])
            latest_run = db.scalar(
                select(IngestionRun)
                .where(IngestionRun.provider_code == source["code"])
                .order_by(IngestionRun.started_at.desc(), IngestionRun.id.desc())
                .limit(1)
            )
            sources.append({
                **source,
                "configured": bool(provider and provider.enabled),
                "status": latest_run.status if latest_run else "not_ingested",
                "last_run_at": (
                    latest_run.finished_at.isoformat()
                    if latest_run and latest_run.finished_at else None
                ),
            })
        return sources


@app.get("/api/v1/schemes", tags=["funds"])
def list_schemes(fund_type: str | None = None) -> list[dict]:
    with SessionLocal() as db:
        query = select(FundScheme).where(FundScheme.active.is_(True))
        if fund_type:
            query = query.where(FundScheme.fund_type == fund_type)
        schemes = db.scalars(query.order_by(FundScheme.name)).all()
        return [
            {"id": item.id, "name": item.name, "fund_type": item.fund_type,
             "provider_scheme_code": item.provider_scheme_code, "category": item.category,
             "plan": item.plan, "option": item.option}
            for item in schemes
        ]

@app.get("/api/v1/schemes/search", tags=["funds"])
def search_schemes(
    q: str | None = Query(default=None, max_length=120),
    fund_type: str | None = Query(default=None, pattern="^(mutual_fund|sif)$"),
    category: str | None = Query(default=None, max_length=120),
    plan: str | None = Query(default=None, max_length=40),
    option: str | None = Query(default=None, max_length=60),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict:
    """Search the public fund catalogue with bounded pagination."""
    with SessionLocal() as db:
        query = select(FundScheme).where(FundScheme.active.is_(True))
        if q and q.strip():
            search_term = q.strip()
            identifier_match = select(SchemeIdentifier.id).where(
                SchemeIdentifier.scheme_id == FundScheme.id,
                SchemeIdentifier.identifier_value.ilike(f"%{search_term}%"),
            ).exists()
            query = query.where(or_(
                FundScheme.name.ilike(f"%{search_term}%"),
                FundScheme.provider_scheme_code.ilike(f"%{search_term}%"),
                identifier_match,
            ))
        if fund_type:
            query = query.where(FundScheme.fund_type == fund_type)
        if category and category.strip():
            query = query.where(FundScheme.category.ilike(f"%{category.strip()}%"))
        if plan:
            query = query.where(FundScheme.plan == plan)
        if option:
            query = query.where(FundScheme.option == option)

        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        schemes = db.scalars(
            query.order_by(FundScheme.name, FundScheme.id).limit(limit).offset(offset)
        ).all()
        return {
            "items": [
                {
                    "id": item.id,
                    "name": item.name,
                    "fund_type": item.fund_type,
                    "provider_scheme_code": item.provider_scheme_code,
                    "category": item.category,
                    "plan": item.plan,
                    "option": item.option,
                }
                for item in schemes
            ],
            "total": total,
            "limit": limit,
            "offset": offset,
        }


@app.get("/api/v1/schemes/{scheme_id}", tags=["funds"])
def get_scheme(scheme_id: int) -> dict:
    """Return a scheme profile with effective-dated identifiers and metadata history."""
    with SessionLocal() as db:
        scheme = db.get(FundScheme, scheme_id)
        if scheme is None:
            raise HTTPException(status_code=404, detail="Scheme not found")
        provider = db.get(Provider, scheme.provider_id)
        identifiers = db.scalars(
            select(SchemeIdentifier)
            .where(SchemeIdentifier.scheme_id == scheme.id)
            .order_by(SchemeIdentifier.identifier_type, SchemeIdentifier.valid_from)
        ).all()
        snapshots = db.scalars(
            select(SchemeMetadataSnapshot)
            .where(SchemeMetadataSnapshot.scheme_id == scheme.id)
            .order_by(
                SchemeMetadataSnapshot.effective_date.desc(),
                SchemeMetadataSnapshot.captured_at.desc(),
            )
            .limit(50)
        ).all()
        return {
            "id": scheme.id,
            "name": scheme.name,
            "fund_type": scheme.fund_type,
            "provider_scheme_code": scheme.provider_scheme_code,
            "category": scheme.category,
            "plan": scheme.plan,
            "option": scheme.option,
            "active": scheme.active,
            "source": {
                "provider_code": provider.code if provider else None,
                "provider_name": provider.name if provider else None,
                "authority": provider.authority if provider else None,
            },
            "identifiers": [
                {
                    "type": item.identifier_type,
                    "value": item.identifier_value,
                    "valid_from": item.valid_from.isoformat() if item.valid_from else None,
                    "valid_to": item.valid_to.isoformat() if item.valid_to else None,
                }
                for item in identifiers
            ],
            "metadata_history": [
                {
                    "effective_date": item.effective_date.isoformat(),
                    "captured_at": item.captured_at.isoformat() if item.captured_at else None,
                    "name": item.name,
                    "plan": item.plan,
                    "option": item.option,
                    "category": item.category,
                }
                for item in snapshots
            ],
        }


@app.get("/api/v1/schemes/{scheme_id}/nav", tags=["funds"])
def get_scheme_nav_history(
    scheme_id: int,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> dict:
    """Return paginated NAV observations with source and quality provenance."""
    with SessionLocal() as db:
        scheme = db.get(FundScheme, scheme_id)
        if scheme is None:
            raise HTTPException(status_code=404, detail="Scheme not found")
        query = select(NavObservation).where(NavObservation.scheme_id == scheme.id)
        total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        observations = db.execute(
            select(NavObservation, RawSourceArchive)
            .outerjoin(
                RawSourceArchive,
                RawSourceArchive.id == NavObservation.raw_source_archive_id,
            )
            .where(NavObservation.scheme_id == scheme.id)
            .order_by(
                NavObservation.effective_date.desc(),
                NavObservation.id.desc(),
            ).limit(limit).offset(offset)
        ).all()
        return {
            "items": [
                {
                    "effective_date": item.effective_date.isoformat(),
                    "nav": str(item.nav),
                    "currency": item.currency,
                    "quality_state": item.quality_state,
                    "quality_reason": item.quality_reason,
                    "source_url": item.source_url,
                    "retrieved_at": item.retrieved_at.isoformat() if item.retrieved_at else None,
                    "published_at": item.published_at.isoformat() if item.published_at else None,
                    "parser_version": item.parser_version,
                    "source_archive": ({
                        "sha256": archive.content_sha256,
                        "byte_size": archive.byte_size,
                        "archived_at": archive.retrieved_at.isoformat() if archive.retrieved_at else None,
                        "parser_version": archive.parser_version,
                    } if archive else None),
                }
                for item, archive in observations
            ],
            "total": total,
            "limit": limit,
            "offset": offset,
        }


@app.get("/api/v1/schemes/{scheme_id}/transparency", tags=["data"])
def get_scheme_transparency(scheme_id: int) -> dict:
    """Expose source provenance and verification state without exposing archive storage keys."""
    with SessionLocal() as db:
        scheme = db.get(FundScheme, scheme_id)
        if scheme is None:
            raise HTTPException(status_code=404, detail="Scheme not found")
        provider = db.get(Provider, scheme.provider_id)
        latest = db.scalar(
            select(NavObservation)
            .where(NavObservation.scheme_id == scheme.id)
            .order_by(
                NavObservation.effective_date.desc(),
                NavObservation.id.desc(),
            )
            .limit(1)
        )
        quality_counts = db.execute(
            select(NavObservation.quality_state, func.count(NavObservation.id))
            .where(NavObservation.scheme_id == scheme.id)
            .group_by(NavObservation.quality_state)
        ).all()
        metadata_count = db.scalar(
            select(func.count()).select_from(SchemeMetadataSnapshot)
            .where(SchemeMetadataSnapshot.scheme_id == scheme.id)
        ) or 0
        identifier_count = db.scalar(
            select(func.count()).select_from(SchemeIdentifier)
            .where(SchemeIdentifier.scheme_id == scheme.id)
        ) or 0
        return {
            "scheme_id": scheme.id,
            "scheme_name": scheme.name,
            "source": {
                "provider_code": provider.code if provider else None,
                "provider_name": provider.name if provider else None,
                "authority": provider.authority if provider else None,
                "source_url": latest.source_url if latest else None,
            },
            "nav": {
                "latest_effective_date": latest.effective_date.isoformat() if latest else None,
                "latest_retrieved_at": latest.retrieved_at.isoformat() if latest and latest.retrieved_at else None,
                "quality_state": latest.quality_state if latest else "no_data",
                "quality_reason": latest.quality_reason if latest else "No NAV observations are available.",
                "published_at": latest.published_at.isoformat() if latest and latest.published_at else None,
                "freshness_assessment": "not_assessed",
            },
            "coverage": {
                "nav_observations": sum(count for _, count in quality_counts),
                "metadata_snapshots": metadata_count,
                "identifier_periods": identifier_count,
                "quality_state_counts": {
                    state: count for state, count in quality_counts
                },
            },
            "trust_policy": {
                "verified_requires_primary_source_validation": True,
                "cross_checked_requires_independent_source": True,
                "unverified_data_is_not_presented_as_verified": True,
            },
        }

@app.get("/api/v1/transparency/overview", tags=["data"])
def transparency_overview() -> dict:
    """Aggregate source, ingestion, NAV quality, and audit state for the public transparency view."""
    with SessionLocal() as db:
        nav_quality = db.execute(
            select(NavObservation.quality_state, func.count(NavObservation.id))
            .group_by(NavObservation.quality_state)
        ).all()
        check_statuses = db.execute(
            select(DataQualityCheck.status, func.count(DataQualityCheck.id))
            .group_by(DataQualityCheck.status)
        ).all()
        run_statuses = db.execute(
            select(IngestionRun.status, func.count(IngestionRun.id))
            .group_by(IngestionRun.status)
        ).all()
        latest_nav = db.scalar(
            select(NavObservation)
            .order_by(
                NavObservation.effective_date.desc(),
                NavObservation.id.desc(),
            )
            .limit(1)
        )
        recent_runs = db.scalars(
            select(IngestionRun)
            .order_by(IngestionRun.started_at.desc(), IngestionRun.id.desc())
            .limit(10)
        ).all()
        total_schemes = db.scalar(
            select(func.count()).select_from(FundScheme)
            .where(FundScheme.active.is_(True))
        ) or 0
        total_nav = sum(count for _, count in nav_quality)
        return {
            "coverage": {
                "active_schemes": total_schemes,
                "nav_observations": total_nav,
                "nav_quality_states": {
                    state: count for state, count in nav_quality
                },
            },
            "latest_data": {
                "effective_date": latest_nav.effective_date.isoformat() if latest_nav else None,
                "retrieved_at": latest_nav.retrieved_at.isoformat() if latest_nav and latest_nav.retrieved_at else None,
                "freshness_assessment": "not_assessed",
            },
            "ingestion_runs": {
                "status_counts": {status: count for status, count in run_statuses},
                "recent": [
                    {
                        "id": run.id,
                        "provider_code": run.provider_code,
                        "dataset": run.dataset,
                        "status": run.status,
                        "records_seen": run.records_seen,
                        "records_written": run.records_written,
                        "started_at": run.started_at.isoformat() if run.started_at else None,
                        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
                    }
                    for run in recent_runs
                ],
            },
            "quality_checks": {
                "status_counts": {status: count for status, count in check_statuses},
            },
            "trust_policy": {
                "verified_requires_primary_source_validation": True,
                "cross_checked_requires_independent_source": True,
                "secondary_sources_require_licensing_or_permission": True,
                "raw_archive_objects_are_private": True,
                "no_sample_financial_data": True,
            },
        }

