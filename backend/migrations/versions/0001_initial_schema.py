"""Create the initial canonical Fundscope schema."""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "providers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("authority", sa.String(length=30), nullable=False),
        sa.Column("terms_url", sa.String(length=500), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("code", name="uq_providers_code"),
    )
    op.create_index("ix_providers_code", "providers", ["code"], unique=True)

    op.create_table(
        "fund_schemes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider_id", sa.Integer(), sa.ForeignKey("providers.id"), nullable=False),
        sa.Column("provider_scheme_code", sa.String(length=80), nullable=False),
        sa.Column("canonical_id", sa.String(length=100), nullable=True),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("fund_type", sa.String(length=20), nullable=False),
        sa.Column("plan", sa.String(length=40), nullable=True),
        sa.Column("option", sa.String(length=60), nullable=True),
        sa.Column("category", sa.String(length=120), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("provider_id", "provider_scheme_code", name="uq_scheme_provider_code"),
    )
    op.create_index("ix_fund_schemes_provider_id", "fund_schemes", ["provider_id"])
    op.create_index("ix_fund_schemes_canonical_id", "fund_schemes", ["canonical_id"])
    op.create_index("ix_fund_schemes_name", "fund_schemes", ["name"])
    op.create_index("ix_fund_schemes_fund_type", "fund_schemes", ["fund_type"])

    op.create_table(
        "scheme_identifiers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheme_id", sa.Integer(), sa.ForeignKey("fund_schemes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("identifier_type", sa.String(length=30), nullable=False),
        sa.Column("identifier_value", sa.String(length=120), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.UniqueConstraint("scheme_id", "identifier_type", "identifier_value", name="uq_scheme_identifier"),
    )
    op.create_index("ix_scheme_identifiers_scheme_id", "scheme_identifiers", ["scheme_id"])
    op.create_index("ix_scheme_identifiers_identifier_value", "scheme_identifiers", ["identifier_value"])

    op.create_table(
        "nav_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheme_id", sa.Integer(), sa.ForeignKey("fund_schemes.id"), nullable=False),
        sa.Column("provider_id", sa.Integer(), sa.ForeignKey("providers.id"), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("nav", sa.Numeric(20, 6), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw_payload_ref", sa.String(length=500), nullable=True),
        sa.Column("raw_value", sa.String(length=80), nullable=False),
        sa.Column("parser_version", sa.String(length=40), nullable=False),
        sa.Column("quality_state", sa.String(length=30), nullable=False),
        sa.Column("quality_reason", sa.Text(), nullable=True),
        sa.UniqueConstraint("scheme_id", "effective_date", "provider_id", name="uq_nav_scheme_date_provider"),
    )
    op.create_index("ix_nav_observations_scheme_id", "nav_observations", ["scheme_id"])
    op.create_index("ix_nav_observations_provider_id", "nav_observations", ["provider_id"])
    op.create_index("ix_nav_observations_effective_date", "nav_observations", ["effective_date"])
    op.create_index("ix_nav_observations_quality_state", "nav_observations", ["quality_state"])

    op.create_table(
        "ingestion_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider_code", sa.String(length=40), nullable=False),
        sa.Column("dataset", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("records_seen", sa.Integer(), nullable=False),
        sa.Column("records_written", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=True),
    )
    op.create_index("ix_ingestion_runs_provider_code", "ingestion_runs", ["provider_code"])
    op.create_index("ix_ingestion_runs_status", "ingestion_runs", ["status"])


def downgrade():
    op.drop_index("ix_ingestion_runs_status", table_name="ingestion_runs")
    op.drop_index("ix_ingestion_runs_provider_code", table_name="ingestion_runs")
    op.drop_table("ingestion_runs")
    op.drop_index("ix_nav_observations_quality_state", table_name="nav_observations")
    op.drop_index("ix_nav_observations_effective_date", table_name="nav_observations")
    op.drop_index("ix_nav_observations_provider_id", table_name="nav_observations")
    op.drop_index("ix_nav_observations_scheme_id", table_name="nav_observations")
    op.drop_table("nav_observations")
    op.drop_index("ix_scheme_identifiers_identifier_value", table_name="scheme_identifiers")
    op.drop_index("ix_scheme_identifiers_scheme_id", table_name="scheme_identifiers")
    op.drop_table("scheme_identifiers")
    op.drop_index("ix_fund_schemes_fund_type", table_name="fund_schemes")
    op.drop_index("ix_fund_schemes_name", table_name="fund_schemes")
    op.drop_index("ix_fund_schemes_canonical_id", table_name="fund_schemes")
    op.drop_index("ix_fund_schemes_provider_id", table_name="fund_schemes")
    op.drop_table("fund_schemes")
    op.drop_index("ix_providers_code", table_name="providers")
    op.drop_table("providers")
