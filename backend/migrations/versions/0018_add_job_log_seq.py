"""Add job_log.seq: the line's number within its job, so lines written in the same clock tick keep their order.

Revision: 0018 (after 0017)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
Nullable, so existing rows need no backfill (expand only, rule P8).
"""

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("job_log", sa.Column("seq", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("job_log", "seq")
