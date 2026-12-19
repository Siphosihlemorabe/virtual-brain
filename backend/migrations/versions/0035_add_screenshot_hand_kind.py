"""Add screenshot.hand_kind: what the learner says a screenshot really is, to measure the screen reader (F25).

Revision: 0035 (after 0034)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("screenshot", sa.Column("hand_kind", sa.String(20), nullable=True))


def downgrade() -> None:
    op.drop_column("screenshot", "hand_kind")
