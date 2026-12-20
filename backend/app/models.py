from sqlalchemy import String, Date, DateTime, Numeric, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

class Provider(Base):
    __tablename__ = "providers"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    official_url: Mapped[str] = mapped_column(String(500))

class Scheme(Base):
    __tablename__ = "schemes"
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_scheme_code: Mapped[str] = mapped_column(String(40), index=True)
    scheme_name: Mapped[str] = mapped_column(String(500), index=True)
    fund_house: Mapped[str | None] = mapped_column(String(250), nullable=True)
    isin_growth_or_payout: Mapped[str | None] = mapped_column(String(20), nullable=True)
    isin_reinvestment: Mapped[str | None] = mapped_column(String(20), nullable=True)
    source_category: Mapped[str | None] = mapped_column(String(250), nullable=True)
    source_scheme_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    __table_args__ = (UniqueConstraint("provider_scheme_code", name="uq_scheme_provider_code"),)

class NavObservation(Base):
    __tablename__ = "nav_observations"
    id: Mapped[int] = mapped_column(primary_key=True)
    scheme_id: Mapped[int] = mapped_column(index=True)
    nav_date: Mapped[object] = mapped_column(Date, index=True)
    nav: Mapped[object] = mapped_column(Numeric(24, 8))
    source_code: Mapped[str] = mapped_column(String(40), index=True)
    source_url: Mapped[str] = mapped_column(String(500))
    retrieved_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now())
    raw_line: Mapped[str] = mapped_column(Text)
    verification_status: Mapped[str] = mapped_column(String(30), default="primary-source")
    __table_args__ = (UniqueConstraint("scheme_id", "nav_date", "source_code", name="uq_nav_observation"),)

class IngestionRun(Base):
    __tablename__ = "ingestion_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_code: Mapped[str] = mapped_column(String(40), index=True)
    started_at: Mapped[object] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30))
    records_seen: Mapped[int] = mapped_column(default=0)
    records_saved: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_url: Mapped[str] = mapped_column(String(500))
