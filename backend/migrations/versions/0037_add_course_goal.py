"""Add course.goal: what the learner is studying and why (F27): {topic, reason, target_date, level}; null = not given.

Revision: 0037 (after 0036)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("course", sa.Column("goal", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("course", "goal")
