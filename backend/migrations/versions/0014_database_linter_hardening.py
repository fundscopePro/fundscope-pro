"""Harden trigger function resolution and index ingestion-run foreign key."""

from alembic import op

revision = "0014_database_linter_hardening"
down_revision = "0013_nav_evidence_truncate"
branch_labels = None
depends_on = None


def upgrade():
    # The trigger body only raises a fixed exception. Restrict its resolution
    # path to pg_catalog so objects in writable schemas cannot shadow names.
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "ALTER FUNCTION public.reject_nav_evidence_mutation() "
            "SET search_path = pg_catalog"
        )

    # Cover the FK used to associate source evidence with an ingestion run.
    # This also benefits deletes/updates of the referenced ingestion row.
    op.create_index(
        "ix_nav_source_observations_ingestion_run_id",
        "nav_source_observations",
        ["ingestion_run_id"],
    )


def downgrade():
    # Intentionally retain the function's hardened search_path on downgrade;
    # reverting it would reintroduce a security warning. Only remove the
    # performance index added by this revision.
    op.drop_index(
        "ix_nav_source_observations_ingestion_run_id",
        table_name="nav_source_observations",
    )
