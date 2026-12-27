"""Prevent TRUNCATE from bypassing append-only NAV evidence triggers."""

from alembic import op

revision = "0013_nav_evidence_truncate"
down_revision = "0012_provider_idx_cleanup"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # Row-level UPDATE/DELETE triggers do not fire for TRUNCATE. These
    # statement-level guards close that bypass for append-only evidence.
    op.execute(
        """
        CREATE TRIGGER trg_nav_source_observations_no_truncate
        BEFORE TRUNCATE ON public.nav_source_observations
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.reject_nav_evidence_mutation()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_nav_reconciliation_events_no_truncate
        BEFORE TRUNCATE ON public.nav_reconciliation_events
        FOR EACH STATEMENT
        EXECUTE FUNCTION public.reject_nav_evidence_mutation()
        """
    )


def downgrade():
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_nav_reconciliation_events_no_truncate
        ON public.nav_reconciliation_events
        """
    )
    op.execute(
        """
        DROP TRIGGER IF EXISTS trg_nav_source_observations_no_truncate
        ON public.nav_source_observations
        """
    )
