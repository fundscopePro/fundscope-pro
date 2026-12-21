"""Add immutable raw provider payload archive metadata."""
from alembic import op
import sqlalchemy as sa

revision = "0002_raw_source_archives"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "raw_source_archives",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("provider_code", sa.String(length=40), nullable=False),
        sa.Column("dataset", sa.String(length=80), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=500), nullable=False),
        sa.Column("parser_version", sa.String(length=40), nullable=False),
        sa.UniqueConstraint("provider_code", "content_sha256", name="uq_raw_archive_provider_hash"),
        sa.UniqueConstraint("storage_key", name="uq_raw_source_archives_storage_key"),
    )
    op.create_index("ix_raw_source_archives_provider_code", "raw_source_archives", ["provider_code"])
    op.create_index("ix_raw_source_archives_dataset", "raw_source_archives", ["dataset"])
    op.create_index("ix_raw_archive_retrieved_at", "raw_source_archives", ["retrieved_at"])


def downgrade():
    op.drop_index("ix_raw_archive_retrieved_at", table_name="raw_source_archives")
    op.drop_index("ix_raw_source_archives_dataset", table_name="raw_source_archives")
    op.drop_index("ix_raw_source_archives_provider_code", table_name="raw_source_archives")
    op.drop_table("raw_source_archives")
