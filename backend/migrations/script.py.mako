"""\n\n"""
from alembic import op
import sqlalchemy as sa
\nrevision = repr(up_revision)
down_revision = repr(down_revision)
branch_labels = repr(branch_labels)
depends_on = repr(depends_on)


def upgrade():
    upgrades


def downgrade():
    downgrades
