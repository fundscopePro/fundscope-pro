"""Add durable NAV data-quality check results."""
from alembic import op
import sqlalchemy as sa

revision = "0003_data_quality_checks"
down_revision = "0002_raw_source_archives"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "data_quality_checks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider_code", sa.String(length=40), nullable=False),
        sa.Column("dataset", sa.String(length=80), nullable=False),
        sa.Column("check_type", sa.String(length=60), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("observed_value", sa.String(length=200), nullable=True),
        sa.Column("expected_value", sa.String(length=200), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_data_quality_checks_provider_code", "data_quality_checks", ["provider_code"])
    op.create_index("ix_data_quality_checks_provider_checked", "data_quality_checks", ["provider_code", "checked_at"])
    op.create_index("ix_data_quality_checks_status", "data_quality_checks", ["status"])


def downgrade():
    op.drop_index("ix_data_quality_checks_status", table_name="data_quality_checks")
    op.drop_index("ix_data_quality_checks_provider_checked", table_name="data_quality_checks")
    op.drop_index("ix_data_quality_checks_provider_code", table_name="data_quality_checks")
    op.drop_table("data_quality_checks")
