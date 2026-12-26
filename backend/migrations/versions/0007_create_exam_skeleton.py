"""Create the exam_skeleton table.

Revision: 0007 (after 0006)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "exam_skeleton",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("code", sa.String(20), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("guide_version", sa.String(200), nullable=False),
        sa.UniqueConstraint("code", name="uq_exam_skeleton_code"),
        sa.PrimaryKeyConstraint("id", name="pk_exam_skeleton"),
    )


def downgrade() -> None:
    op.drop_table("exam_skeleton")
