"""Protect source-linked scheme metadata history with RLS and immutability."""

from alembic import op

revision = "0011_scheme_metadata_hardening"
down_revision = "0010_platform_role_events"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute(
        "ALTER TABLE public.scheme_metadata_snapshots ENABLE ROW LEVEL SECURITY"
    )
    op.execute(
        "REVOKE ALL PRIVILEGES ON TABLE public.scheme_metadata_snapshots "
        "FROM anon, authenticated"
    )
    op.execute(
        "REVOKE ALL PRIVILEGES ON SEQUENCE public.scheme_metadata_snapshots_id_seq "
        "FROM anon, authenticated"
    )
    op.execute(
        """
        CREATE TRIGGER trg_scheme_metadata_snapshots_immutable
        BEFORE UPDATE OR DELETE ON public.scheme_metadata_snapshots
        FOR EACH ROW EXECUTE FUNCTION public.reject_nav_evidence_mutation()
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_scheme_metadata_snapshots_no_truncate
        BEFORE TRUNCATE ON public.scheme_metadata_snapshots
        FOR EACH STATEMENT EXECUTE FUNCTION public.reject_nav_evidence_mutation()
        """
    )


def downgrade():
    # Deliberately retain RLS, revoked client grants and immutability triggers.
    # Re-exposing or mutating source-linked history is not a safe downgrade.
    pass
