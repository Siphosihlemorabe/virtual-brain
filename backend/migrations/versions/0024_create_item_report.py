"""Create the item_report table: "This question is wrong" and the Reviewer's verdict (F20).

Revision: 0024 (after 0023)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "item_report",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("outcome", sa.String(20), nullable=False),
        sa.Column("reviewer_note", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["item_id"], ["item.id"], name="fk_item_report_item_id_item"),
        sa.ForeignKeyConstraint(["learner_id"], ["learner.id"], name="fk_item_report_learner_id_learner"),
        sa.PrimaryKeyConstraint("id", name="pk_item_report"),
    )


def downgrade() -> None:
    op.drop_table("item_report")
