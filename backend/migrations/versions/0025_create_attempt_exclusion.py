"""Create the attempt_exclusion table: answers the Brain skips, without editing the attempts log (F20).

Revision: 0025 (after 0024)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "attempt_exclusion",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempt_id", sa.Uuid(), nullable=False),
        sa.Column("reason", sa.String(20), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["attempt_id"], ["attempt.id"], name="fk_attempt_exclusion_attempt_id_attempt"),
        sa.ForeignKeyConstraint(["report_id"], ["item_report.id"], name="fk_attempt_exclusion_report_id_item_report"),
        sa.PrimaryKeyConstraint("id", name="pk_attempt_exclusion"),
        sa.UniqueConstraint("attempt_id", name="uq_attempt_exclusion_attempt_id"),
    )


def downgrade() -> None:
    op.drop_table("attempt_exclusion")
