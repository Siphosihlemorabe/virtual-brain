"""Create the course table.

Revision: 0010 (after 0009)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("platform", sa.String(100), nullable=True),
        sa.Column("skeleton_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["learner_id"], ["learner.id"], name="fk_course_learner_id_learner"),
        sa.ForeignKeyConstraint(["skeleton_id"], ["exam_skeleton.id"], name="fk_course_skeleton_id_exam_skeleton"),
        sa.PrimaryKeyConstraint("id", name="pk_course"),
    )


def downgrade() -> None:
    op.drop_table("course")
