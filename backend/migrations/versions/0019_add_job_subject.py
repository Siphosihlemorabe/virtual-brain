"""Add job.subject: what a job is about (e.g. "segment:<id>"), so a segment's job can be found.

Revision: 0019 (after 0018)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
Nullable, so existing rows need no backfill (expand only, rule P8).
"""

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("job", sa.Column("subject", sa.String(100), nullable=True))


def downgrade() -> None:
    op.drop_column("job", "subject")
