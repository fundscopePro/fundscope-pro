from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import Provider, Scheme, NavObservation, IngestionRun
from ..providers.amfi import parse_amfi_nav

AMFI_CODE = "AMFI_MF_NAV"
AMFI_NAME = "Association of Mutual Funds in India"

def ingest_amfi_text(db: Session, text: str, final_url: str) -> dict:
    provider = db.scalar(select(Provider).where(Provider.code == AMFI_CODE))
    if provider is None:
        provider = Provider(code=AMFI_CODE, name=AMFI_NAME, official_url=final_url)
        db.add(provider)
        db.flush()
    run = IngestionRun(source_code=AMFI_CODE, status="processing", source_url=final_url)
    db.add(run)
    db.flush()
    rows = parse_amfi_nav(text)
    saved = 0
    try:
        for row in rows:
            scheme = db.scalar(select(Scheme).where(Scheme.provider_scheme_code == row.scheme_code))
            if scheme is None:
                scheme = Scheme(provider_scheme_code=row.scheme_code, scheme_name=row.scheme_name,
                    fund_house=row.fund_house, isin_growth_or_payout=row.isin_growth_or_payout,
                    isin_reinvestment=row.isin_reinvestment, source_category=row.category,
                    source_scheme_type=row.scheme_type)
                db.add(scheme)
                db.flush()
            else:
                scheme.scheme_name = row.scheme_name
                scheme.fund_house = row.fund_house or scheme.fund_house
                scheme.isin_growth_or_payout = row.isin_growth_or_payout or scheme.isin_growth_or_payout
                scheme.isin_reinvestment = row.isin_reinvestment or scheme.isin_reinvestment
                scheme.source_category = row.category or scheme.source_category
                scheme.source_scheme_type = row.scheme_type or scheme.source_scheme_type
            existing = db.scalar(select(NavObservation).where(NavObservation.scheme_id==scheme.id,
                NavObservation.nav_date==row.nav_date, NavObservation.source_code==AMFI_CODE))
            if existing:
                existing.nav = row.nav; existing.source_url = final_url; existing.raw_line = row.raw_line
            else:
                db.add(NavObservation(scheme_id=scheme.id, nav_date=row.nav_date, nav=row.nav,
                    source_code=AMFI_CODE, source_url=final_url, raw_line=row.raw_line,
                    verification_status="primary-source"))
                saved += 1
        run.status = "success"; run.records_seen = len(rows); run.records_saved = saved
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        return {"run_id":run.id,"source":AMFI_CODE,"records_seen":len(rows),
            "new_observations":saved,"status":"success","source_url":final_url}
    except Exception:
        db.rollback()
        raise
