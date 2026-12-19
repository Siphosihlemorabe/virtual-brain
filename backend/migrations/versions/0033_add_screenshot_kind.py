"""Add screenshot.kind: what the screen reader saw (video, quiz, coding_exercise, other), null until read (F25).

Revision: 0033 (after 0032)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0033"
down_revision = "0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("screenshot", sa.Column("kind", sa.String(20), nullable=True))


def downgrade() -> None:
    op.drop_column("screenshot", "kind")
