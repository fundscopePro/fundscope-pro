"""Add server-owned platform role assignment event ledger."""

from alembic import op
import sqlalchemy as sa

revision = "0010_platform_role_events"
down_revision = "0009_nav_reconciliation_ledger"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "platform_role_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("target_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("role_code", sa.String(40), nullable=False),
        sa.Column("event_type", sa.String(20), nullable=False),
        sa.Column("actor_type", sa.String(20), nullable=False),
        sa.Column("actor_subject", sa.String(200), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("idempotency_key", sa.String(160), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("idempotency_key", name="uq_platform_role_events_idempotency_key"),
        sa.CheckConstraint(
            "role_code IN ('advisor', 'researcher', 'data_steward', 'platform_admin')",
            name="ck_platform_role_events_role_code",
        ),
        sa.CheckConstraint(
            "event_type IN ('granted', 'revoked')",
            name="ck_platform_role_events_event_type",
        ),
        sa.CheckConstraint(
            "actor_type IN ('system', 'service', 'user')",
            name="ck_platform_role_events_actor_type",
        ),
        sa.CheckConstraint(
            "length(trim(actor_subject)) > 0",
            name="ck_platform_role_events_actor_subject",
        ),
        sa.CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_platform_role_events_reason",
        ),
    )
    op.create_index(
        "ix_platform_role_events_target_role_time",
        "platform_role_events",
        ["target_user_id", "role_code", "occurred_at", "id"],
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE public.platform_role_events ENABLE ROW LEVEL SECURITY")
        op.execute(
            "REVOKE ALL PRIVILEGES ON TABLE public.platform_role_events "
            "FROM anon, authenticated"
        )
        op.execute(
            "REVOKE ALL PRIVILEGES ON SEQUENCE public.platform_role_events_id_seq "
            "FROM anon, authenticated"
        )
        op.execute(
            """
            CREATE TRIGGER trg_platform_role_events_immutable
            BEFORE UPDATE OR DELETE ON public.platform_role_events
            FOR EACH ROW EXECUTE FUNCTION public.reject_nav_evidence_mutation()
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_platform_role_events_no_truncate
            BEFORE TRUNCATE ON public.platform_role_events
            FOR EACH STATEMENT EXECUTE FUNCTION public.reject_nav_evidence_mutation()
            """
        )


def downgrade():
    bind = op.get_bind()
    count = bind.execute(
        sa.text("SELECT COUNT(*) FROM platform_role_events")
    ).scalar_one()
    if count:
        raise RuntimeError(
            "Refusing to downgrade platform role history: "
            "role assignment audit events exist and must not be destroyed."
        )

    if bind.dialect.name == "postgresql":
        op.execute(
            "DROP TRIGGER IF EXISTS trg_platform_role_events_no_truncate "
            "ON public.platform_role_events"
        )
        op.execute(
            "DROP TRIGGER IF EXISTS trg_platform_role_events_immutable "
            "ON public.platform_role_events"
        )

    op.drop_index(
        "ix_platform_role_events_target_role_time",
        table_name="platform_role_events",
    )
    op.drop_table("platform_role_events")
