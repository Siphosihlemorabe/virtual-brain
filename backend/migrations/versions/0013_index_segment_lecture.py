"""Index segment by (lecture_id, position): a lecture's segments in order.

Revision: 0013 (after 0012)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_segment_lecture_id_position", "segment", ["lecture_id", "position"])


def downgrade() -> None:
    op.drop_index("ix_segment_lecture_id_position", table_name="segment")
