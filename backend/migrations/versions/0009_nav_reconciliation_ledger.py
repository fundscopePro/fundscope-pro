"""Add immutable NAV source evidence and reconciliation audit ledger."""

from alembic import op
import sqlalchemy as sa

revision = "0009_nav_reconciliation_ledger"
down_revision = "0008_public_schema_acl"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "nav_observations",
        sa.Column("source_observation_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_nav_observations_source_observation_id",
        "nav_observations",
        ["source_observation_id"],
    )

    op.create_table(
        "nav_source_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheme_id", sa.Integer(), sa.ForeignKey("fund_schemes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("provider_id", sa.Integer(), sa.ForeignKey("providers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("provider_code", sa.String(40), nullable=False),
        sa.Column("dataset", sa.String(20), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("raw_source_archive_id", sa.Integer(), sa.ForeignKey("raw_source_archives.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("ingestion_run_id", sa.Integer(), sa.ForeignKey("ingestion_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_row_number", sa.Integer(), nullable=True),
        sa.Column("source_record_key", sa.String(160), nullable=True),
        sa.Column("row_fingerprint", sa.String(64), nullable=False),
        sa.Column("raw_value", sa.String(80), nullable=False),
        sa.Column("nav", sa.Numeric(20, 6), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("parser_version", sa.String(40), nullable=False),
        sa.Column("validation_state", sa.String(30), nullable=False, server_default="parsed"),
        sa.Column("validation_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("raw_source_archive_id", "row_fingerprint", name="uq_nav_source_observation_archive_fingerprint"),
        sa.CheckConstraint("dataset IN ('mutual_fund', 'sif')", name="ck_nav_source_observation_dataset"),
        sa.CheckConstraint("nav > 0", name="ck_nav_source_observation_nav_positive"),
        sa.CheckConstraint("length(row_fingerprint) = 64", name="ck_nav_source_observation_fingerprint_length"),
    )
    op.create_index("ix_nav_source_observation_scheme_date", "nav_source_observations", ["scheme_id", "effective_date"])
    op.create_index("ix_nav_source_observation_provider_date", "nav_source_observations", ["provider_id", "effective_date"])

    with op.batch_alter_table("nav_observations") as batch_op:
        batch_op.create_foreign_key(
            "fk_nav_observations_source_observation_id",
            "nav_source_observations",
            ["source_observation_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "nav_reconciliation_cases",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("scheme_id", sa.Integer(), sa.ForeignKey("fund_schemes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("dataset", sa.String(20), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("scheme_id", "effective_date", "dataset", "currency", name="uq_nav_reconciliation_case_scope"),
        sa.CheckConstraint("dataset IN ('mutual_fund', 'sif')", name="ck_nav_reconciliation_case_dataset"),
        sa.CheckConstraint("status IN ('open', 'resolved', 'reopened')", name="ck_nav_reconciliation_case_status"),
    )
    op.create_index("ix_nav_reconciliation_case_status_updated", "nav_reconciliation_cases", ["status", "updated_at"])

    op.create_table(
        "nav_reconciliation_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("case_id", sa.Integer(), sa.ForeignKey("nav_reconciliation_cases.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_observation_id", sa.Integer(), sa.ForeignKey("nav_source_observations.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("event_type", sa.String(30), nullable=False),
        sa.Column("actor_type", sa.String(20), nullable=False),
        sa.Column("actor_subject", sa.String(200), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("idempotency_key", sa.String(160), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("idempotency_key", name="uq_nav_reconciliation_events_idempotency_key"),
        sa.CheckConstraint(
            "event_type IN ('candidate_added', 'marked_discrepant', 'accepted', 'rejected', 'superseded', 'reopened', 'case_closed')",
            name="ck_nav_reconciliation_event_type",
        ),
        sa.CheckConstraint("actor_type IN ('system', 'service', 'user')", name="ck_nav_reconciliation_event_actor_type"),
        sa.CheckConstraint("length(trim(actor_subject)) > 0", name="ck_nav_reconciliation_event_actor_subject"),
        sa.CheckConstraint(
            "event_type IN ('case_closed', 'reopened') OR source_observation_id IS NOT NULL",
            name="ck_nav_reconciliation_event_observation_required",
        ),
        sa.CheckConstraint(
            "event_type IN ('candidate_added', 'marked_discrepant') OR (reason IS NOT NULL AND length(trim(reason)) > 0)",
            name="ck_nav_reconciliation_event_decision_reason",
        ),
    )
    op.create_index("ix_nav_reconciliation_event_case_time", "nav_reconciliation_events", ["case_id", "occurred_at"])
    op.create_index("ix_nav_reconciliation_event_observation", "nav_reconciliation_events", ["source_observation_id"])

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for table_name in (
            "nav_source_observations",
            "nav_reconciliation_cases",
            "nav_reconciliation_events",
        ):
            op.execute(f'ALTER TABLE public."{table_name}" ENABLE ROW LEVEL SECURITY')
        op.execute(
            "REVOKE ALL PRIVILEGES ON TABLE public.nav_source_observations, "
            "public.nav_reconciliation_cases, public.nav_reconciliation_events "
            "FROM anon, authenticated"
        )
        op.execute(
            "REVOKE ALL PRIVILEGES ON SEQUENCE "
            "public.nav_source_observations_id_seq, "
            "public.nav_reconciliation_cases_id_seq, "
            "public.nav_reconciliation_events_id_seq FROM anon, authenticated"
        )
        op.execute(
            """
            CREATE FUNCTION public.reject_nav_evidence_mutation()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION 'NAV evidence and reconciliation events are append-only'
                    USING ERRCODE = '55000';
            END;
            $$
            """
        )
        op.execute(
            "REVOKE ALL ON FUNCTION public.reject_nav_evidence_mutation() "
            "FROM PUBLIC, anon, authenticated"
        )
        op.execute(
            """
            CREATE TRIGGER trg_nav_source_observations_immutable
            BEFORE UPDATE OR DELETE ON public.nav_source_observations
            FOR EACH ROW EXECUTE FUNCTION public.reject_nav_evidence_mutation()
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_nav_reconciliation_events_immutable
            BEFORE UPDATE OR DELETE ON public.nav_reconciliation_events
            FOR EACH ROW EXECUTE FUNCTION public.reject_nav_evidence_mutation()
            """
        )


def downgrade():
    bind = op.get_bind()
    for table_name in (
        "nav_reconciliation_events",
        "nav_reconciliation_cases",
        "nav_source_observations",
    ):
        count = bind.execute(sa.text(f'SELECT COUNT(*) FROM "{table_name}"')).scalar_one()
        if count:
            raise RuntimeError(
                "Refusing to downgrade NAV reconciliation ledger: "
                "append-only evidence exists and must not be destroyed."
            )

    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_nav_reconciliation_events_immutable ON public.nav_reconciliation_events")
        op.execute("DROP TRIGGER IF EXISTS trg_nav_source_observations_immutable ON public.nav_source_observations")
        op.execute("DROP FUNCTION IF EXISTS public.reject_nav_evidence_mutation()")

    op.drop_index("ix_nav_reconciliation_event_observation", table_name="nav_reconciliation_events")
    op.drop_index("ix_nav_reconciliation_event_case_time", table_name="nav_reconciliation_events")
    op.drop_table("nav_reconciliation_events")
    op.drop_index("ix_nav_reconciliation_case_status_updated", table_name="nav_reconciliation_cases")
    op.drop_table("nav_reconciliation_cases")
    op.drop_index("ix_nav_observations_source_observation_id", table_name="nav_observations")
    with op.batch_alter_table("nav_observations") as batch_op:
        batch_op.drop_constraint("fk_nav_observations_source_observation_id", type_="foreignkey")
        batch_op.drop_column("source_observation_id")
    op.drop_index("ix_nav_source_observation_provider_date", table_name="nav_source_observations")
    op.drop_index("ix_nav_source_observation_scheme_date", table_name="nav_source_observations")
    op.drop_table("nav_source_observations")
