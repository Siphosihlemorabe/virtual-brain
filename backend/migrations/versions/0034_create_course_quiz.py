"""Create the course_quiz table: a course's own quiz questions, written out from screenshots (F25).

Revision: 0034 (after 0033)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
screenshot_id has no foreign key: the question is kept as course content if its screenshot is deleted.
"""

import sqlalchemy as sa
from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course_quiz",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("screenshot_id", sa.Uuid(), nullable=False),
        sa.Column("lecture_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("concept_ids", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["lecture_id"], ["lecture.id"], name="fk_course_quiz_lecture_id_lecture"),
        sa.PrimaryKeyConstraint("id", name="pk_course_quiz"),
    )


def downgrade() -> None:
    op.drop_table("course_quiz")
