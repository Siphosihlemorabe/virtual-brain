"""Add job.result: what a handler found, for whoever follows the job (e.g. a capture with no speech).

Revision: 0031 (after 0030)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("job", sa.Column("result", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("job", "result")
