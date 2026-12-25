"""Link ingestion runs to the exact archived source payload."""
from alembic import op
import sqlalchemy as sa

revision = "0004_ingestion_run_archive_link"
down_revision = "0003_data_quality_checks"
branch_labels = None
depends_on = None


def upgrade():
    # Batch mode supports SQLite CI and PostgreSQL production migrations.
    with op.batch_alter_table("ingestion_runs") as batch_op:
        batch_op.add_column(
            sa.Column("raw_source_archive_id", sa.Integer(), nullable=True),
        )
        batch_op.create_foreign_key(
            "fk_ingestion_runs_raw_source_archive",
            "raw_source_archives",
            ["raw_source_archive_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            "ix_ingestion_runs_raw_source_archive_id",
            ["raw_source_archive_id"],
        )


def downgrade():
    with op.batch_alter_table("ingestion_runs") as batch_op:
        batch_op.drop_index("ix_ingestion_runs_raw_source_archive_id")
        batch_op.drop_constraint(
            "fk_ingestion_runs_raw_source_archive",
            type_="foreignkey",
        )
        batch_op.drop_column("raw_source_archive_id")
