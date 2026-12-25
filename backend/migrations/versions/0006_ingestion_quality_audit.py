"""Link data-quality checks to the ingestion run that produced them."""
from alembic import op
import sqlalchemy as sa

revision = "0006_ingestion_quality_audit"
down_revision = "0005_scheme_metadata_history"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("data_quality_checks") as batch_op:
        batch_op.add_column(sa.Column("ingestion_run_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_data_quality_checks_ingestion_run_id",
            "ingestion_runs",
            ["ingestion_run_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index(
            "ix_data_quality_checks_ingestion_run_id",
            ["ingestion_run_id"],
            unique=False,
        )


def downgrade():
    with op.batch_alter_table("data_quality_checks") as batch_op:
        batch_op.drop_index("ix_data_quality_checks_ingestion_run_id")
        batch_op.drop_constraint(
            "fk_data_quality_checks_ingestion_run_id",
            type_="foreignkey",
        )
        batch_op.drop_column("ingestion_run_id")
