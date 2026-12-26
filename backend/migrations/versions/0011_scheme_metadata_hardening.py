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
    # Retain RLS and revoked client grants. Remove only the triggers so the
    # predecessor migration can safely remove their shared trigger function.
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            "DROP TRIGGER IF EXISTS trg_scheme_metadata_snapshots_no_truncate "
            "ON public.scheme_metadata_snapshots"
        )
        op.execute(
            "DROP TRIGGER IF EXISTS trg_scheme_metadata_snapshots_immutable "
            "ON public.scheme_metadata_snapshots"
        )
