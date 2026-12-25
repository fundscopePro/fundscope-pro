from datetime import date, datetime, timezone
from decimal import Decimal
from sqlalchemy import (
    Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric, String,
    Text, UniqueConstraint, JSON
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base


def utc_now():
    return datetime.now(timezone.utc)


class Provider(Base):
    __tablename__ = "providers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    authority: Mapped[str] = mapped_column(String(30), default="secondary")
    terms_url: Mapped[str | None] = mapped_column(String(500))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    schemes: Mapped[list["FundScheme"]] = relationship(back_populates="provider")


class FundScheme(Base):
    __tablename__ = "fund_schemes"
    __table_args__ = (UniqueConstraint("provider_id", "provider_scheme_code", name="uq_scheme_provider_code"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"), index=True)
    provider_scheme_code: Mapped[str] = mapped_column(String(80))
    canonical_id: Mapped[str | None] = mapped_column(String(100), index=True)
    name: Mapped[str] = mapped_column(String(300), index=True)
    fund_type: Mapped[str] = mapped_column(String(20), default="mutual_fund", index=True)
    plan: Mapped[str | None] = mapped_column(String(40))
    option: Mapped[str | None] = mapped_column(String(60))
    category: Mapped[str | None] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    provider: Mapped[Provider] = relationship(back_populates="schemes")
    identifiers: Mapped[list["SchemeIdentifier"]] = relationship(back_populates="scheme", cascade="all, delete-orphan")
    metadata_snapshots: Mapped[list["SchemeMetadataSnapshot"]] = relationship(back_populates="scheme", cascade="all, delete-orphan")
    observations: Mapped[list["NavObservation"]] = relationship(back_populates="scheme")


class SchemeMetadataSnapshot(Base):
    """Immutable source-linked snapshot of a scheme's descriptive metadata."""
    __tablename__ = "scheme_metadata_snapshots"
    __table_args__ = (
        UniqueConstraint("scheme_id", "raw_source_archive_id", name="uq_scheme_metadata_archive"),
        Index("ix_scheme_metadata_scheme_captured", "scheme_id", "captured_at"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("fund_schemes.id", ondelete="CASCADE"), index=True)
    raw_source_archive_id: Mapped[int] = mapped_column(ForeignKey("raw_source_archives.id"), index=True)
    effective_date: Mapped[date] = mapped_column(Date)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    name: Mapped[str] = mapped_column(String(300))
    plan: Mapped[str | None] = mapped_column(String(40))
    option: Mapped[str | None] = mapped_column(String(60))
    category: Mapped[str | None] = mapped_column(String(120))
    scheme: Mapped[FundScheme] = relationship(back_populates="metadata_snapshots")


class SchemeIdentifier(Base):
    __tablename__ = "scheme_identifiers"
    __table_args__ = (UniqueConstraint("scheme_id", "identifier_type", "identifier_value", "valid_from", name="uq_scheme_identifier_period"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("fund_schemes.id", ondelete="CASCADE"), index=True)
    identifier_type: Mapped[str] = mapped_column(String(30))
    identifier_value: Mapped[str] = mapped_column(String(120), index=True)
    valid_from: Mapped[date | None] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    scheme: Mapped[FundScheme] = relationship(back_populates="identifiers")


class NavObservation(Base):
    __tablename__ = "nav_observations"
    __table_args__ = (
        UniqueConstraint("scheme_id", "effective_date", "provider_id", name="uq_nav_scheme_date_provider"),
        Index("ix_nav_effective_date", "effective_date"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("fund_schemes.id"), index=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"), index=True)
    effective_date: Mapped[date] = mapped_column(Date, index=True)
    nav: Mapped[Decimal] = mapped_column(Numeric(20, 6))
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    source_url: Mapped[str] = mapped_column(String(500))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    raw_payload_ref: Mapped[str | None] = mapped_column(String(500))
    raw_source_archive_id: Mapped[int | None] = mapped_column(
        ForeignKey("raw_source_archives.id", ondelete="SET NULL"), index=True
    )
    raw_value: Mapped[str] = mapped_column(String(80))
    parser_version: Mapped[str] = mapped_column(String(40), default="1")
    quality_state: Mapped[str] = mapped_column(String(30), default="unverified", index=True)
    quality_reason: Mapped[str | None] = mapped_column(Text)
    scheme: Mapped[FundScheme] = relationship(back_populates="observations")


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_code: Mapped[str] = mapped_column(String(40), index=True)
    dataset: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(30), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    records_seen: Mapped[int] = mapped_column(Integer, default=0)
    records_written: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(500))
    raw_source_archive_id: Mapped[int | None] = mapped_column(
        ForeignKey("raw_source_archives.id", ondelete="SET NULL"), index=True
    )


class RawSourceArchive(Base):
    """Immutable metadata for an archived provider response payload."""
    __tablename__ = "raw_source_archives"
    __table_args__ = (
        UniqueConstraint("provider_code", "content_sha256", name="uq_raw_archive_provider_hash"),
        Index("ix_raw_archive_retrieved_at", "retrieved_at"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_code: Mapped[str] = mapped_column(String(40), index=True)
    dataset: Mapped[str] = mapped_column(String(80), index=True)
    source_url: Mapped[str] = mapped_column(String(500))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    content_sha256: Mapped[str] = mapped_column(String(64))
    byte_size: Mapped[int] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True)
    parser_version: Mapped[str] = mapped_column(String(40))


class DataQualityCheck(Base):
    __tablename__ = "data_quality_checks"
    __table_args__ = (
        Index("ix_data_quality_checks_provider_checked", "provider_code", "checked_at"),
        Index("ix_data_quality_checks_status", "status"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_code: Mapped[str] = mapped_column(String(40), index=True)
    dataset: Mapped[str] = mapped_column(String(80), default="nav")
    check_type: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20))
    severity: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(Text)
    observed_value: Mapped[str | None] = mapped_column(String(200))
    expected_value: Mapped[str | None] = mapped_column(String(200))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    ingestion_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("ingestion_runs.id", ondelete="SET NULL"), index=True
    )
