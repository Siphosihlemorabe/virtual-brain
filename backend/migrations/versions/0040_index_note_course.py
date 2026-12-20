"""Index note by (course_id, created_at): a course's notes, newest first.

Revision: 0040 (after 0039)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0040"
down_revision = "0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_note_course_id_created_at", "note", ["course_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_note_course_id_created_at", table_name="note")
