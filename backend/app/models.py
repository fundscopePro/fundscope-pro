from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID
from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String,
    Text, UniqueConstraint, JSON, Uuid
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
    source_observation_id: Mapped[int | None] = mapped_column(
        ForeignKey("nav_source_observations.id", ondelete="SET NULL"), index=True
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


class NavSourceObservation(Base):
    """Immutable evidence row parsed from one verified raw source archive."""

    __tablename__ = "nav_source_observations"
    __table_args__ = (
        UniqueConstraint(
            "raw_source_archive_id", "row_fingerprint",
            name="uq_nav_source_observation_archive_fingerprint",
        ),
        Index("ix_nav_source_observation_scheme_date", "scheme_id", "effective_date"),
        Index("ix_nav_source_observation_provider_date", "provider_id", "effective_date"),
        CheckConstraint("dataset IN ('mutual_fund', 'sif')", name="ck_nav_source_observation_dataset"),
        CheckConstraint("nav > 0", name="ck_nav_source_observation_nav_positive"),
        CheckConstraint("length(row_fingerprint) = 64", name="ck_nav_source_observation_fingerprint_length"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("fund_schemes.id", ondelete="RESTRICT"), nullable=False)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id", ondelete="RESTRICT"), nullable=False)
    provider_code: Mapped[str] = mapped_column(String(40), nullable=False)
    dataset: Mapped[str] = mapped_column(String(20), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    raw_source_archive_id: Mapped[int] = mapped_column(ForeignKey("raw_source_archives.id", ondelete="RESTRICT"), nullable=False)
    ingestion_run_id: Mapped[int | None] = mapped_column(ForeignKey("ingestion_runs.id", ondelete="SET NULL"))
    source_row_number: Mapped[int | None] = mapped_column(Integer)
    source_record_key: Mapped[str | None] = mapped_column(String(160))
    row_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_value: Mapped[str] = mapped_column(String(80), nullable=False)
    nav: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    parser_version: Mapped[str] = mapped_column(String(40), nullable=False)
    validation_state: Mapped[str] = mapped_column(String(30), nullable=False, default="parsed")
    validation_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class NavReconciliationCase(Base):
    """Mutable current-state projection for one scheme/date/dataset discrepancy."""

    __tablename__ = "nav_reconciliation_cases"
    __table_args__ = (
        UniqueConstraint("scheme_id", "effective_date", "dataset", "currency", name="uq_nav_reconciliation_case_scope"),
        Index("ix_nav_reconciliation_case_status_updated", "status", "updated_at"),
        CheckConstraint("dataset IN ('mutual_fund', 'sif')", name="ck_nav_reconciliation_case_dataset"),
        CheckConstraint("status IN ('open', 'resolved', 'reopened')", name="ck_nav_reconciliation_case_status"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scheme_id: Mapped[int] = mapped_column(ForeignKey("fund_schemes.id", ondelete="RESTRICT"), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    dataset: Mapped[str] = mapped_column(String(20), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class NavReconciliationEvent(Base):
    """Append-only audit event; database trigger rejects UPDATE and DELETE."""

    __tablename__ = "nav_reconciliation_events"
    __table_args__ = (
        Index("ix_nav_reconciliation_event_case_time", "case_id", "occurred_at"),
        Index("ix_nav_reconciliation_event_observation", "source_observation_id"),
        CheckConstraint(
            "event_type IN ('candidate_added', 'marked_discrepant', 'accepted', 'rejected', 'superseded', 'reopened', 'case_closed')",
            name="ck_nav_reconciliation_event_type",
        ),
        CheckConstraint("actor_type IN ('system', 'service', 'user')", name="ck_nav_reconciliation_event_actor_type"),
        CheckConstraint("length(trim(actor_subject)) > 0", name="ck_nav_reconciliation_event_actor_subject"),
        CheckConstraint(
            "event_type IN ('case_closed', 'reopened') OR source_observation_id IS NOT NULL",
            name="ck_nav_reconciliation_event_observation_required",
        ),
        CheckConstraint(
            "event_type IN ('candidate_added', 'marked_discrepant') OR (reason IS NOT NULL AND length(trim(reason)) > 0)",
            name="ck_nav_reconciliation_event_decision_reason",
        ),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("nav_reconciliation_cases.id", ondelete="RESTRICT"), nullable=False)
    source_observation_id: Mapped[int | None] = mapped_column(ForeignKey("nav_source_observations.id", ondelete="RESTRICT"))
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    # Stable authenticated subject; deliberately not coupled to an unconfigured auth provider.
    actor_subject: Mapped[str] = mapped_column(String(200), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict | None] = mapped_column(JSON)
    idempotency_key: Mapped[str | None] = mapped_column(String(160), unique=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class PlatformRoleEvent(Base):
    """Append-only server-owned role grant/revoke history."""

    __tablename__ = "platform_role_events"
    __table_args__ = (
        Index(
            "ix_platform_role_events_target_role_time",
            "target_user_id", "role_code", "occurred_at", "id",
        ),
        CheckConstraint(
            "role_code IN ('advisor', 'researcher', 'data_steward', 'platform_admin')",
            name="ck_platform_role_events_role_code",
        ),
        CheckConstraint(
            "event_type IN ('granted', 'revoked')",
            name="ck_platform_role_events_event_type",
        ),
        CheckConstraint(
            "actor_type IN ('system', 'service', 'user')",
            name="ck_platform_role_events_actor_type",
        ),
        CheckConstraint(
            "length(trim(actor_subject)) > 0",
            name="ck_platform_role_events_actor_subject",
        ),
        CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_platform_role_events_reason",
        ),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Kept as an immutable UUID rather than cascading to auth.users: role audit
    # history must survive account deletion and Auth-provider lifecycle changes.
    target_user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    role_code: Mapped[str] = mapped_column(String(40), nullable=False)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_subject: Mapped[str] = mapped_column(String(200), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON)
    idempotency_key: Mapped[str | None] = mapped_column(String(160), unique=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
