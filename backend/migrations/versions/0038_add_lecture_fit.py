"""Add lecture.fit: does the lecture fit its course? {score, reason, status, really} (F28); null = not judged.

Revision: 0038 (after 0037)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("lecture", sa.Column("fit", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("lecture", "fit")
