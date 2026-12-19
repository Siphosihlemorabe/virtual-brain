"""Create the course_quiz_answer table: how the learner did on a course's own quiz, in their words (F25).

Revision: 0036 (after 0035)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course_quiz_answer",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.Column("course_quiz_id", sa.Uuid(), nullable=False),
        sa.Column("outcome", sa.String(30), nullable=False),
        sa.Column("concept_ids", sa.JSON(), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["learner_id"], ["learner.id"], name="fk_course_quiz_answer_learner_id_learner"),
        sa.ForeignKeyConstraint(
            ["course_quiz_id"], ["course_quiz.id"], name="fk_course_quiz_answer_course_quiz_id_course_quiz"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_course_quiz_answer"),
        sa.UniqueConstraint("learner_id", "course_quiz_id", name="uq_course_quiz_answer_learner_id_course_quiz_id"),
    )


def downgrade() -> None:
    op.drop_table("course_quiz_answer")
