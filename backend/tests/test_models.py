from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db import Base
from app.models import Provider, FundScheme, NavObservation
from datetime import date
from decimal import Decimal


def test_scheme_and_nav_observation_persist():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    with Session() as db:
        provider = Provider(code="AMFI", name="Association of Mutual Funds in India", authority="primary")
        db.add(provider)
        db.flush()
        scheme = FundScheme(provider_id=provider.id, provider_scheme_code="100001", name="Test Scheme", fund_type="mutual_fund")
        db.add(scheme)
        db.flush()
        observation = NavObservation(
            scheme_id=scheme.id, provider_id=provider.id, effective_date=date(2026, 1, 1),
            nav=Decimal("12.345600"), raw_value="12.3456", source_url="https://example.org/nav",
            quality_state="unverified"
        )
        db.add(observation)
        db.commit()
        assert db.query(NavObservation).one().nav == Decimal("12.345600")
