"""Link each NAV observation to its exact raw source archive."""

from alembic import op
import sqlalchemy as sa

revision = "0007_nav_source_archive_link"
down_revision = "0006_ingestion_quality_audit"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "nav_observations",
        sa.Column("raw_source_archive_id", sa.Integer(), nullable=True),
    )

    # Backfill older rows through their existing private storage-key reference.
    # Observations without a matching archive remain explicitly unlinked.
    op.execute(
        """
        UPDATE nav_observations
        SET raw_source_archive_id = (
            SELECT archives.id
            FROM raw_source_archives AS archives
            WHERE archives.storage_key = nav_observations.raw_payload_ref
            LIMIT 1
        )
        WHERE raw_payload_ref IS NOT NULL
          AND EXISTS (
            SELECT 1
            FROM raw_source_archives AS archives
            WHERE archives.storage_key = nav_observations.raw_payload_ref
          )
        """
    )

    with op.batch_alter_table("nav_observations") as batch_op:
        batch_op.create_foreign_key(
            "fk_nav_observations_raw_source_archive_id",
            "raw_source_archives",
            ["raw_source_archive_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            "ix_nav_observations_raw_source_archive_id",
            ["raw_source_archive_id"],
            unique=False,
        )


def downgrade():
    with op.batch_alter_table("nav_observations") as batch_op:
        batch_op.drop_index("ix_nav_observations_raw_source_archive_id")
        batch_op.drop_constraint(
            "fk_nav_observations_raw_source_archive_id",
            type_="foreignkey",
        )
        batch_op.drop_column("raw_source_archive_id")
