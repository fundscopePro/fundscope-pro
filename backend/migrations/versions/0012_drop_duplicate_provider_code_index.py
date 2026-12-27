"""Remove the redundant unique provider-code index.

The providers.code unique constraint already owns an equivalent unique index.
Keeping the separately-created ix_providers_code index duplicates storage and
write overhead without adding a query capability.
"""

from alembic import op

revision = "0012_drop_duplicate_provider_code_index"
down_revision = "0011_scheme_metadata_hardening"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_index("ix_providers_code", table_name="providers")


def downgrade():
    op.create_index("ix_providers_code", "providers", ["code"], unique=True)
