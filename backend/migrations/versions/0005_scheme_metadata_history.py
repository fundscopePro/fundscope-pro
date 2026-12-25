"""Add immutable source-linked scheme metadata history."""
from alembic import op
import sqlalchemy as sa

revision = "0005_scheme_metadata_history"
down_revision = "0004_ingestion_run_archive_link"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "scheme_metadata_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheme_id", sa.Integer(), sa.ForeignKey("fund_schemes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("raw_source_archive_id", sa.Integer(), sa.ForeignKey("raw_source_archives.id"), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("plan", sa.String(length=40), nullable=True),
        sa.Column("option", sa.String(length=60), nullable=True),
        sa.Column("category", sa.String(length=120), nullable=True),
        sa.UniqueConstraint("scheme_id", "raw_source_archive_id", name="uq_scheme_metadata_archive"),
    )
    op.create_index("ix_scheme_metadata_snapshots_scheme_id", "scheme_metadata_snapshots", ["scheme_id"])
    op.create_index("ix_scheme_metadata_snapshots_raw_source_archive_id", "scheme_metadata_snapshots", ["raw_source_archive_id"])
    op.create_index("ix_scheme_metadata_scheme_captured", "scheme_metadata_snapshots", ["scheme_id", "captured_at"])

    # Allow a retired ISIN to become valid again in a later effective period.
    with op.batch_alter_table("scheme_identifiers") as batch_op:
        batch_op.drop_constraint("uq_scheme_identifier", type_="unique")
        batch_op.create_unique_constraint(
            "uq_scheme_identifier_period",
            ["scheme_id", "identifier_type", "identifier_value", "valid_from"],
        )


def downgrade():
    with op.batch_alter_table("scheme_identifiers") as batch_op:
        batch_op.drop_constraint("uq_scheme_identifier_period", type_="unique")
        batch_op.create_unique_constraint(
            "uq_scheme_identifier", ["scheme_id", "identifier_type", "identifier_value"]
        )
    op.drop_index("ix_scheme_metadata_scheme_captured", table_name="scheme_metadata_snapshots")
    op.drop_index("ix_scheme_metadata_snapshots_raw_source_archive_id", table_name="scheme_metadata_snapshots")
    op.drop_index("ix_scheme_metadata_snapshots_scheme_id", table_name="scheme_metadata_snapshots")
    op.drop_table("scheme_metadata_snapshots")
