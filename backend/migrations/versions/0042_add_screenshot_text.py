"""Add screenshot.text: the text the screen reader copied from a screenshot, for search (F29).

Revision: 0042 (after 0041)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("screenshot", sa.Column("text", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("screenshot", "text")
