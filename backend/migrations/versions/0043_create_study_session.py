"""Create the study_session table: one sitting of study, grouping the lectures recorded in it (F30).

Revision: 0043 (after 0042)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "study_session",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(["learner_id"], ["learner.id"], name="fk_study_session_learner_id_learner"),
        sa.PrimaryKeyConstraint("id", name="pk_study_session"),
    )


def downgrade() -> None:
    op.drop_table("study_session")
