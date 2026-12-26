"""Index attempt by item_id: how each question performs (item quality).

Revision: 0023 (after 0022)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_attempt_item_id", "attempt", ["item_id"])


def downgrade() -> None:
    op.drop_index("ix_attempt_item_id", table_name="attempt")
