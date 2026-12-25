import os

import pytest
from sqlalchemy import create_engine, text


@pytest.mark.skipif(
    not os.getenv("FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"),
    reason="requires the dedicated PostgreSQL security CI database",
)
def test_public_schema_client_roles_have_no_table_or_future_object_access():
    engine = create_engine(os.environ["FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"])
    tables = (
        "alembic_version",
        "providers",
        "fund_schemes",
        "scheme_identifiers",
        "nav_observations",
        "ingestion_runs",
        "raw_source_archives",
        "data_quality_checks",
    )
    privileges = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER", "MAINTAIN")

    with engine.begin() as connection:
        for table in tables:
            for role in ("anon", "authenticated"):
                for privilege in privileges:
                    allowed = connection.execute(
                        text("SELECT has_table_privilege(:role, :table_name, :privilege)"),
                        {
                            "role": role,
                            "table_name": f"public.{table}",
                            "privilege": privilege,
                        },
                    ).scalar_one()
                    assert allowed is False, f"{role} unexpectedly has {privilege} on {table}"

            rls_enabled = connection.execute(
                text(
                    "SELECT relrowsecurity FROM pg_class "
                    "WHERE oid = to_regclass(:table_name)"
                ),
                {"table_name": f"public.{table}"},
            ).scalar_one()
            assert rls_enabled is True, f"RLS is not enabled on {table}"

        # Existing function grants, including PostgreSQL's implicit PUBLIC
        # execution privilege, are revoked.
        for function in ("security_existing_function_test()",):
            for role in ("anon", "authenticated"):
                allowed = connection.execute(
                    text("SELECT has_function_privilege(:role, :function_name, 'EXECUTE')"),
                    {"role": role, "function_name": f"public.{function}"},
                ).scalar_one()
                assert allowed is False, f"{role} unexpectedly can execute {function}"

        # Existing sequence grants are revoked too.
        sequences = connection.execute(
            text(
                "SELECT schemaname || '.' || sequencename "
                "FROM pg_sequences WHERE schemaname = 'public'"
            )
        ).scalars().all()
        for sequence in sequences:
            for role in ("anon", "authenticated"):
                allowed = connection.execute(
                    text("SELECT has_sequence_privilege(:role, :sequence_name, 'USAGE,SELECT,UPDATE')"),
                    {"role": role, "sequence_name": sequence},
                ).scalar_one()
                assert allowed is False, f"{role} unexpectedly has sequence privileges on {sequence}"

        # Default ACLs must not re-grant client access to future objects.
        leaked_defaults = connection.execute(
            text(
                """
                SELECT count(*)
                FROM pg_default_acl AS defaults
                CROSS JOIN LATERAL aclexplode(defaults.defaclacl) AS acl
                WHERE defaults.defaclnamespace = 'public'::regnamespace
                  AND acl.grantee::regrole::text IN ('anon', 'authenticated')
                  AND defaults.defaclobjtype IN ('r', 'S', 'f')
                """
            )
        ).scalar_one()
        assert leaked_defaults == 0

        # Exercise default privileges for both object-creating roles.
        connection.execute(
            text(
                "CREATE TABLE public.security_default_postgres_test "
                "(id BIGSERIAL PRIMARY KEY)"
            )
        )
        connection.execute(text("SET ROLE supabase_admin"))
        connection.execute(
            text(
                "CREATE TABLE public.security_default_supabase_admin_test "
                "(id BIGSERIAL PRIMARY KEY)"
            )
        )
        connection.execute(
            text(
                "CREATE FUNCTION public.security_default_postgres_function_test() "
                "RETURNS integer LANGUAGE sql AS 'SELECT 1'"
            )
        )
        connection.execute(text("SET ROLE supabase_admin"))
        connection.execute(
            text(
                "CREATE FUNCTION public.security_default_supabase_admin_function_test() "
                "RETURNS integer LANGUAGE sql AS 'SELECT 1'"
            )
        )
        connection.execute(text("RESET ROLE"))

        for function in (
            "security_default_postgres_function_test()",
            "security_default_supabase_admin_function_test()",
        ):
            for role in ("anon", "authenticated"):
                allowed = connection.execute(
                    text("SELECT has_function_privilege(:role, :function_name, 'EXECUTE')"),
                    {"role": role, "function_name": f"public.{function}"},
                ).scalar_one()
                assert allowed is False, f"{role} can execute future function {function}"

        for table in (
            "security_default_postgres_test",
            "security_default_supabase_admin_test",
        ):
            for role in ("anon", "authenticated"):
                allowed = connection.execute(
                    text("SELECT has_table_privilege(:role, :table_name, 'SELECT')"),
                    {"role": role, "table_name": f"public.{table}"},
                ).scalar_one()
                assert allowed is False, f"{role} can read future table {table}"

            sequence = connection.execute(
                text("SELECT pg_get_serial_sequence(:table_name, 'id')"),
                {"table_name": f"public.{table}"},
            ).scalar_one()
            for role in ("anon", "authenticated"):
                allowed = connection.execute(
                    text("SELECT has_sequence_privilege(:role, :sequence_name, 'USAGE,SELECT,UPDATE')"),
                    {"role": role, "sequence_name": sequence},
                ).scalar_one()
                assert allowed is False, f"{role} can use future sequence {sequence}"

        connection.execute(
            text(
                "DROP TABLE public.security_default_postgres_test, "
                "public.security_default_supabase_admin_test"
            )
        )
        connection.execute(
            text(
                "DROP FUNCTION public.security_existing_function_test(), "
                "public.security_default_postgres_function_test(), "
                "public.security_default_supabase_admin_function_test()"
            )
        )

    engine.dispose()
