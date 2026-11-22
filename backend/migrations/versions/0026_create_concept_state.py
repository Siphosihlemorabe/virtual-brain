"""Create the concept_state table: the Brain's belief per learner and concept (F8-F10).

Revision: 0026 (after 0025)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "concept_state",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.Column("concept_id", sa.Uuid(), nullable=False),
        sa.Column("p_mastery", sa.Float(), nullable=False),
        sa.Column("fsrs_card", sa.JSON(), nullable=False),
        sa.Column("first_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_correct_on_later_day_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recent", sa.JSON(), nullable=False),
        sa.Column("overconfident_seen", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["learner_id"], ["learner.id"], name="fk_concept_state_learner_id_learner"),
        sa.ForeignKeyConstraint(["concept_id"], ["concept.id"], name="fk_concept_state_concept_id_concept"),
        sa.PrimaryKeyConstraint("id", name="pk_concept_state"),
        sa.UniqueConstraint("learner_id", "concept_id", name="uq_concept_state_learner_id_concept_id"),
    )


def downgrade() -> None:
    op.drop_table("concept_state")
