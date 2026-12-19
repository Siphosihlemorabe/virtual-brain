"""Add item.screenshot_id: the screenshot an image-based question rests on (F21). Null: it rests on the transcript.

Revision: 0032 (after 0031)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
No foreign key: it is added to an existing table, and deleting a screenshot must leave the question's history.
"""

import sqlalchemy as sa
from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("item", sa.Column("screenshot_id", sa.Uuid(), nullable=True))


def downgrade() -> None:
    op.drop_column("item", "screenshot_id")
