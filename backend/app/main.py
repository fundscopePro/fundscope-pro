from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from app.db import SessionLocal, engine, settings
from app.models import FundScheme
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


@app.get("/api/v1/sources", tags=["data"])
def list_sources() -> list[dict[str, str]]:
    return [
        {"code": "AMFI", "name": "Association of Mutual Funds in India", "role": "primary", "status": "planned"},
        {"code": "SEBI", "name": "Securities and Exchange Board of India", "role": "regulatory", "status": "reference"},
        {"code": "AMC", "name": "Asset management company disclosures", "role": "primary", "status": "planned"},
        {"code": "MORNINGSTAR", "name": "Morningstar", "role": "licensed", "status": "licence_required"},
        {"code": "MONEYCONTROL", "name": "Moneycontrol", "role": "secondary", "status": "permission_required"},
        {"code": "SIF360", "name": "SIF360", "role": "secondary", "status": "not_connected"},
        {"code": "ADVISORKHOJ", "name": "AdvisorKhoj", "role": "secondary", "status": "not_connected"},
    ]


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
