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
        "scheme_metadata_snapshots",
        "nav_source_observations",
        "nav_reconciliation_cases",
        "nav_reconciliation_events",
        "platform_role_events",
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
        for function in ("security_existing_function_test()", "reject_nav_evidence_mutation()"):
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
                  AND defaults.defaclrole = 'postgres'::regrole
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
        connection.execute(
            text(
                "CREATE FUNCTION public.security_default_postgres_function_test() "
                "RETURNS integer LANGUAGE sql AS 'SELECT 1'"
            )
        )
        # Supabase's managed role is not always assumable by the migration
        # connection. The migration hardens its defaults only when membership
        # is available; platform-owned defaults remain outside the app role's
        # authority otherwise.
        can_manage_supabase_admin = connection.execute(
            text("SELECT pg_has_role(current_user, 'supabase_admin', 'MEMBER')")
        ).scalar_one()
        if can_manage_supabase_admin:
            connection.execute(text("SET ROLE supabase_admin"))
            connection.execute(
                text(
                    "CREATE TABLE public.security_default_supabase_admin_test "
                    "(id BIGSERIAL PRIMARY KEY)"
                )
            )
            connection.execute(text("RESET ROLE"))

        for function in ("security_default_postgres_function_test()",):
            for role in ("anon", "authenticated"):
                allowed = connection.execute(
                    text("SELECT has_function_privilege(:role, :function_name, 'EXECUTE')"),
                    {"role": role, "function_name": f"public.{function}"},
                ).scalar_one()
                assert allowed is False, f"{role} can execute future function {function}"

        future_tables = ["security_default_postgres_test"]
        if can_manage_supabase_admin:
            future_tables.append("security_default_supabase_admin_test")

        for table in future_tables:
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
                "DROP TABLE public.security_default_postgres_test"
                + (
                    ", public.security_default_supabase_admin_test"
                    if can_manage_supabase_admin
                    else ""
                )
            )
        )
        connection.execute(
            text(
                "DROP FUNCTION public.security_existing_function_test(), "
                "public.security_default_postgres_function_test()"
            )
        )

    engine.dispose()



@pytest.mark.skipif(
    not os.getenv("FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"),
    reason="requires the dedicated PostgreSQL security CI database",
)
def test_nav_source_evidence_and_reconciliation_events_are_database_immutable():
    from sqlalchemy.exc import DBAPIError

    engine = create_engine(os.environ["FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"])
    with engine.begin() as connection:
        provider_id = connection.execute(
            text(
                "INSERT INTO providers (code, name, authority, enabled) "
                "VALUES ('IMMUTABILITY_TEST', 'Immutability Test', 'primary', true) "
                "RETURNING id"
            )
        ).scalar_one()
        scheme_id = connection.execute(
            text(
                "INSERT INTO fund_schemes "
                "(provider_id, provider_scheme_code, name, fund_type, active) "
                "VALUES (:provider_id, 'IMMUTABILITY-001', 'Immutability Test Scheme', "
                "'mutual_fund', true) RETURNING id"
            ),
            {"provider_id": provider_id},
        ).scalar_one()
        archive_id = connection.execute(
            text(
                "INSERT INTO raw_source_archives "
                "(provider_code, dataset, source_url, retrieved_at, content_sha256, "
                "byte_size, storage_key, parser_version) "
                "VALUES ('IMMUTABILITY_TEST', 'mutual_fund', "
                "'https://provider.example/nav.txt', now(), :sha, 100, "
                "'security-test/immutable.txt', '1') RETURNING id"
            ),
            {"sha": "c" * 64},
        ).scalar_one()
        snapshot_id = connection.execute(
            text(
                "INSERT INTO scheme_metadata_snapshots "
                "(scheme_id, raw_source_archive_id, effective_date, captured_at, name) "
                "VALUES (:scheme_id, :archive_id, DATE '2026-12-01', now(), "
                "'Immutable Test Scheme') RETURNING id"
            ),
            {"scheme_id": scheme_id, "archive_id": archive_id},
        ).scalar_one()
        observation_id = connection.execute(
            text(
                "INSERT INTO nav_source_observations "
                "(scheme_id, provider_id, provider_code, dataset, effective_date, "
                "retrieved_at, source_url, raw_source_archive_id, row_fingerprint, "
                "raw_value, nav, currency, parser_version) "
                "VALUES (:scheme_id, :provider_id, 'IMMUTABILITY_TEST', 'mutual_fund', "
                "DATE '2026-12-01', now(), 'https://provider.example/nav.txt', "
                ":archive_id, :fingerprint, '12.3456', 12.3456, 'INR', '1') "
                "RETURNING id"
            ),
            {
                "scheme_id": scheme_id,
                "provider_id": provider_id,
                "archive_id": archive_id,
                "fingerprint": "d" * 64,
            },
        ).scalar_one()
        case_id = connection.execute(
            text(
                "INSERT INTO nav_reconciliation_cases "
                "(scheme_id, effective_date, dataset, currency, status) "
                "VALUES (:scheme_id, DATE '2026-12-01', 'mutual_fund', 'INR', 'open') "
                "RETURNING id"
            ),
            {"scheme_id": scheme_id},
        ).scalar_one()
        event_id = connection.execute(
            text(
                "INSERT INTO nav_reconciliation_events "
                "(case_id, source_observation_id, event_type, actor_type, actor_subject) "
                "VALUES (:case_id, :observation_id, 'candidate_added', 'system', "
                "'security-test') RETURNING id"
            ),
            {"case_id": case_id, "observation_id": observation_id},
        ).scalar_one()

    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(
                text("UPDATE nav_source_observations SET nav = 99 WHERE id = :id"),
                {"id": observation_id},
            )

    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM nav_reconciliation_events WHERE id = :id"),
                {"id": event_id},
            )

    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(
                text("UPDATE scheme_metadata_snapshots SET name = 'tampered' WHERE id = :id"),
                {"id": snapshot_id},
            )

    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM scheme_metadata_snapshots WHERE id = :id"),
                {"id": snapshot_id},
            )

    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(text("TRUNCATE TABLE scheme_metadata_snapshots"))

    # Row-level UPDATE/DELETE triggers do not fire for TRUNCATE. Both append-only
    # NAV evidence tables must have statement-level guards as well.
    for table_name in ("nav_source_observations", "nav_reconciliation_events"):
        with pytest.raises(DBAPIError):
            with engine.begin() as connection:
                connection.execute(text(f"TRUNCATE TABLE public.{table_name}"))

    engine.dispose()


@pytest.mark.skipif(
    not os.getenv("FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"),
    reason="requires the dedicated PostgreSQL security CI database",
)
def test_platform_role_events_are_database_immutable():
    from uuid import uuid4
    from sqlalchemy.exc import DBAPIError

    engine = create_engine(os.environ["FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"])
    with engine.begin() as connection:
        event_id = connection.execute(
            text(
                "INSERT INTO platform_role_events "
                "(target_user_id, role_code, event_type, actor_type, actor_subject, reason) "
                "VALUES (:user_id, 'data_steward', 'granted', 'service', "
                "'security-test-service', 'security migration test') RETURNING id"
            ),
            {"user_id": str(uuid4())},
        ).scalar_one()

    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(
                text("UPDATE platform_role_events SET event_type = 'revoked' WHERE id = :id"),
                {"id": event_id},
            )

    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(
                text("DELETE FROM platform_role_events WHERE id = :id"),
                {"id": event_id},
            )

    engine.dispose()



@pytest.mark.skipif(
    not os.getenv("FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"),
    reason="requires the dedicated PostgreSQL security CI database",
)
def test_platform_role_events_cannot_be_truncated():
    from uuid import uuid4
    from sqlalchemy.exc import DBAPIError

    engine = create_engine(os.environ["FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"])
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO platform_role_events "
                "(target_user_id, role_code, event_type, actor_type, actor_subject, reason) "
                "VALUES (:user_id, 'researcher', 'granted', 'service', "
                "'security-test-service', 'truncate protection test')"
            ),
            {"user_id": str(uuid4())},
        )

    with pytest.raises(DBAPIError):
        with engine.begin() as connection:
            connection.execute(text("TRUNCATE TABLE platform_role_events"))

    engine.dispose()


@pytest.mark.skipif(
    not os.getenv("FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"),
    reason="requires the dedicated PostgreSQL security CI database",
)
def test_provider_code_uses_only_the_constraint_backed_unique_index():
    engine = create_engine(os.environ["FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"])
    with engine.connect() as connection:
        redundant_index = connection.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_indexes "
                "WHERE schemaname = 'public' AND tablename = 'providers' "
                "AND indexname = 'ix_providers_code')"
            )
        ).scalar_one()
        constraint_index = connection.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM pg_constraint "
                "WHERE conrelid = 'public.providers'::regclass "
                "AND conname = 'uq_providers_code' AND contype = 'u')"
            )
        ).scalar_one()

    assert redundant_index is False
    assert constraint_index is True
    engine.dispose()


@pytest.mark.skipif(
    not os.getenv("FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"),
    reason="requires the dedicated PostgreSQL security CI database",
)
def test_trigger_function_has_fixed_search_path_and_ingestion_fk_is_indexed():
    engine = create_engine(os.environ["FUND_SCOPE_POSTGRES_SECURITY_TEST_URL"])
    with engine.connect() as connection:
        function_config = connection.execute(
            text(
                "SELECT proconfig FROM pg_proc "
                "WHERE oid = 'public.reject_nav_evidence_mutation()'::regprocedure"
            )
        ).scalar_one()
        index_exists = connection.execute(
            text(
                "SELECT to_regclass("
                "'public.ix_nav_source_observations_ingestion_run_id'"
                ") IS NOT NULL"
            )
        ).scalar_one()

    assert function_config is not None
    assert "search_path=pg_catalog" in function_config
    assert index_exists is True
    engine.dispose()
