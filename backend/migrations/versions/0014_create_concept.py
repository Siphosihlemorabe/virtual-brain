"""Create the concept table: the ideas a course's lectures teach (F4).

Revision: 0014 (after 0013)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "concept",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("normalized_name", sa.String(200), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("first_segment_id", sa.Uuid(), nullable=False),
        sa.Column("task_statement_id", sa.Uuid(), nullable=True),
        sa.ForeignKeyConstraint(["course_id"], ["course.id"], name="fk_concept_course_id_course"),
        sa.ForeignKeyConstraint(["first_segment_id"], ["segment.id"], name="fk_concept_first_segment_id_segment"),
        sa.ForeignKeyConstraint(
            ["task_statement_id"], ["task_statement.id"], name="fk_concept_task_statement_id_task_statement"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_concept"),
        # Part of the same CREATE TABLE statement, so still one change in this migration.
        sa.UniqueConstraint("course_id", "normalized_name", name="uq_concept_course_id_normalized_name"),
    )


def downgrade() -> None:
    op.drop_table("concept")
