"""Add item.note_id: the learner's note a question was written from (F29). Null: written from the lecture.

Revision: 0041 (after 0040)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
No foreign key: deleting a note keeps the question's history.
"""

import sqlalchemy as sa
from alembic import op

revision = "0041"
down_revision = "0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("item", sa.Column("note_id", sa.Uuid(), nullable=True))


def downgrade() -> None:
    op.drop_column("item", "note_id")
