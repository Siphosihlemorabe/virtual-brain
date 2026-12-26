"""Add lecture.study_session_id: the study session a lecture was recorded in, one lecture per tab (F30).

Revision: 0044 (after 0043)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("lecture", sa.Column("study_session_id", sa.Uuid(), nullable=True))


def downgrade() -> None:
    op.drop_column("lecture", "study_session_id")
