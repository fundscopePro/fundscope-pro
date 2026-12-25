"""Restrict Supabase client roles from internal application tables.

The browser accesses Fundscope through FastAPI. Supabase anon/authenticated roles
must not receive direct Data API privileges on provider, ingestion, archive,
quality, or migration tables. Keep RLS enabled as defense in depth.
"""

from alembic import op

revision = "0008_restrict_public_schema_access"
down_revision = "0007_nav_source_archive_link"
branch_labels = None
depends_on = None

_PUBLIC_TABLES = (
    "alembic_version",
    "providers",
    "fund_schemes",
    "scheme_identifiers",
    "nav_observations",
    "ingestion_runs",
    "raw_source_archives",
    "data_quality_checks",
)


def upgrade():
    bind = op.get_bind()
    # SQLite is used by fast unit/migration tests. The production hardening is
    # PostgreSQL-specific and is exercised by the dedicated PostgreSQL CI job.
    if bind.dialect.name != "postgresql":
        return

    for table_name in _PUBLIC_TABLES:
        op.execute(f'ALTER TABLE public."{table_name}" ENABLE ROW LEVEL SECURITY')

    # RLS alone does not remove SQL privileges (notably TRUNCATE). The app's
    # browser never talks to Supabase directly; all public reads go via FastAPI.
    op.execute(
        "REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public "
        "FROM anon, authenticated"
    )
    op.execute(
        "REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public "
        "FROM anon, authenticated"
    )
    op.execute(
        "REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public "
        "FROM anon, authenticated"
    )

    # Supabase projects can carry broad default ACLs for both roles that create
    # application and managed objects. Remove future table/sequence/function
    # grants for the migration owner.
    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public "
        "REVOKE ALL ON TABLES FROM anon, authenticated"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public "
        "REVOKE ALL ON SEQUENCES FROM anon, authenticated"
    )
    op.execute(
        "ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public "
        "REVOKE EXECUTE ON FUNCTIONS FROM anon, authenticated"
    )

    # supabase_admin exists on Supabase-managed projects but not on every
    # PostgreSQL installation, so keep the migration portable.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'supabase_admin') THEN
                EXECUTE 'ALTER DEFAULT PRIVILEGES FOR ROLE supabase_admin IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated';
                EXECUTE 'ALTER DEFAULT PRIVILEGES FOR ROLE supabase_admin IN SCHEMA public REVOKE ALL ON SEQUENCES FROM anon, authenticated';
                EXECUTE 'ALTER DEFAULT PRIVILEGES FOR ROLE supabase_admin IN SCHEMA public REVOKE EXECUTE ON FUNCTIONS FROM anon, authenticated';
            END IF;
        END
        $$
        """
    )


def downgrade():
    # Intentionally do not restore broad client grants. Reintroducing access
    # would undo a security boundary; any future exposure needs explicit,
    # table-specific grants and policies in a reviewed migration.
    pass
