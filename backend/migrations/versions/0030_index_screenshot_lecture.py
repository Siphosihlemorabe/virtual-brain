"""Index screenshot by (lecture_id, at_s): a lecture's screenshots in time order, and those within a segment.

Revision: 0030 (after 0029)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_screenshot_lecture_id_at_s", "screenshot", ["lecture_id", "at_s"])


def downgrade() -> None:
    op.drop_index("ix_screenshot_lecture_id_at_s", table_name="screenshot")
