"""Add item.planted: for a "Spot the error" question (F19), the part swapped into a checked quote, the right part,
and the planted statement. Null for every other question.

Revision: 0045 (after 0044)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("item", sa.Column("planted", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("item", "planted")
