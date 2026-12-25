"""Link ingestion runs to the exact archived source payload."""
from alembic import op
import sqlalchemy as sa

revision = "0004_ingestion_run_archive_link"
down_revision = "0003_data_quality_checks"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "ingestion_runs",
        sa.Column("raw_source_archive_id", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_ingestion_runs_raw_source_archive",
        "ingestion_runs",
        "raw_source_archives",
        ["raw_source_archive_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_ingestion_runs_raw_source_archive_id",
        "ingestion_runs",
        ["raw_source_archive_id"],
    )


def downgrade():
    op.drop_index("ix_ingestion_runs_raw_source_archive_id", table_name="ingestion_runs")
    op.drop_constraint("fk_ingestion_runs_raw_source_archive", "ingestion_runs", type_="foreignkey")
    op.drop_column("ingestion_runs", "raw_source_archive_id")
