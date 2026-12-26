"""Create the task_statement table.

Revision: 0009 (after 0008)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "task_statement",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("domain_id", sa.Uuid(), nullable=False),
        sa.Column("code", sa.String(10), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["domain_id"], ["exam_domain.id"], name="fk_task_statement_domain_id_exam_domain"),
        sa.PrimaryKeyConstraint("id", name="pk_task_statement"),
    )


def downgrade() -> None:
    op.drop_table("task_statement")
