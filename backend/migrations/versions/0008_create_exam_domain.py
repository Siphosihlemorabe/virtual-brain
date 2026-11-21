"""Create the exam_domain table.

Revision: 0008 (after 0007)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "exam_domain",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("skeleton_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(10), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["skeleton_id"], ["exam_skeleton.id"], name="fk_exam_domain_skeleton_id_exam_skeleton"),
        sa.PrimaryKeyConstraint("id", name="pk_exam_domain"),
    )


def downgrade() -> None:
    op.drop_table("exam_domain")
