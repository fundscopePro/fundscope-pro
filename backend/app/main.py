from contextlib import asynccontextmanager
from datetime import datetime, timezone
from fastapi import FastAPI, Depends, HTTPException, Header
from sqlalchemy import select, func
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from .config import settings
from .db import Base, engine, get_db
from .models import Scheme, NavObservation, IngestionRun
from .providers.amfi import fetch_amfi_nav
from .services.ingestion import ingest_amfi_text

@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(title="Fundscope Pro Data API", version="0.1.0", lifespan=lifespan,
    description="Source-traceable financial data API. No synthetic financial records are generated.")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in settings.cors_origins.split(",") if x.strip()], allow_credentials=False, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Content-Type", "X-Ingestion-Key"])

@app.get("/health")
def health():
    return {"status":"ok", "service":"fundscope-pro-api", "time":datetime.now(timezone.utc).isoformat()}

@app.get("/api/v1/sources")
def sources():
    return [
      {"code":"AMFI_MF_NAV", "name":"Association of Mutual Funds in India", "url":settings.amfi_mf_nav_url, "status":"configured", "data_scope":"Mutual fund latest NAV"},
      {"code":"AMFI_SIF_NAV", "name":"AMFI SIF NAV download", "url":settings.amfi_sif_nav_url, "status":"endpoint-verified-not-integrated", "data_scope":"SIF NAV, plan, option and ISIN"},
      {"code":"MORNINGSTAR", "name":"Morningstar", "url":"https://www.morningstar.com/products/data", "status":"licence-required", "data_scope":"Licensed research data"},
      {"code":"MONEYCONTROL", "name":"Moneycontrol", "url":"https://www.moneycontrol.com/", "status":"permission-or-licence-required", "data_scope":"Market information and news"}
    ]

@app.post("/api/v1/ingestion/amfi/mutual-funds")
async def sync_amfi_mf(x_ingestion_key: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not settings.ingestion_api_key:
        raise HTTPException(status_code=503, detail="Ingestion is disabled until INGESTION_API_KEY is configured.")
    if x_ingestion_key != settings.ingestion_api_key:
        raise HTTPException(status_code=401, detail="Invalid ingestion key.")
    try:
        body, final_url = await fetch_amfi_nav(settings.amfi_mf_nav_url, settings.request_timeout_seconds, settings.user_agent)
        return ingest_amfi_text(db, body, final_url)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AMFI ingestion failed: {type(exc).__name__}: {exc}") from exc

@app.get("/api/v1/funds")
def list_funds(q: str | None = None, limit: int = 50, offset: int = 0, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 200))
    stmt = select(Scheme).order_by(Scheme.scheme_name).offset(offset).limit(limit)
    if q:
        stmt = stmt.where(Scheme.scheme_name.ilike(f"%{q}%"))
    return [{"scheme_code":s.provider_scheme_code,"scheme_name":s.scheme_name,"fund_house":s.fund_house,
      "isin_growth_or_payout":s.isin_growth_or_payout,"isin_reinvestment":s.isin_reinvestment,
      "source_category":s.source_category,"source_scheme_type":s.source_scheme_type} for s in db.scalars(stmt).all()]

@app.get("/api/v1/nav/latest")
def latest_nav(limit: int = 100, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 500))
    rows = db.execute(select(NavObservation, Scheme).join(Scheme, Scheme.id == NavObservation.scheme_id)
      .order_by(NavObservation.nav_date.desc(), Scheme.scheme_name).limit(limit)).all()
    return [{"scheme_code":s.provider_scheme_code,"scheme_name":s.scheme_name,"fund_house":s.fund_house,
      "nav":str(n.nav),"nav_date":n.nav_date.isoformat(),"source":n.source_code,"source_url":n.source_url,
      "retrieved_at":n.retrieved_at.isoformat() if n.retrieved_at else None,"verification_status":n.verification_status} for n,s in rows]

@app.get("/api/v1/status")
def status(db: Session = Depends(get_db)):
    return {"schemes":db.scalar(select(func.count()).select_from(Scheme)) or 0,
      "nav_observations":db.scalar(select(func.count()).select_from(NavObservation)) or 0,
      "ingestion_runs":db.scalar(select(func.count()).select_from(IngestionRun)) or 0,
      "last_successful_amfi_run":db.scalar(select(func.max(IngestionRun.completed_at)).where(
        IngestionRun.source_code=="AMFI_MF_NAV", IngestionRun.status=="success"))}
