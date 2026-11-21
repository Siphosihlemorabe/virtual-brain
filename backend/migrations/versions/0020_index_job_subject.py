"""Index job by subject: a segment's job, found quickly.

Revision: 0020 (after 0019)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_job_subject", "job", ["subject"])


def downgrade() -> None:
    op.drop_index("ix_job_subject", table_name="job")
