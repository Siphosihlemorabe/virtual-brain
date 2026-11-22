"""Create the confusion table: pairs of concepts a learner mixes up (F11).

Revision: 0027 (after 0026)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "confusion",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("learner_id", sa.Uuid(), nullable=False),
        sa.Column("concept_id", sa.Uuid(), nullable=False),
        sa.Column("confused_with_id", sa.Uuid(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["learner_id"], ["learner.id"], name="fk_confusion_learner_id_learner"),
        sa.ForeignKeyConstraint(["concept_id"], ["concept.id"], name="fk_confusion_concept_id_concept"),
        sa.ForeignKeyConstraint(["confused_with_id"], ["concept.id"], name="fk_confusion_confused_with_id_concept"),
        sa.PrimaryKeyConstraint("id", name="pk_confusion"),
        sa.UniqueConstraint(
            "learner_id", "concept_id", "confused_with_id", name="uq_confusion_learner_id_concept_id_confused_with_id"
        ),
    )


def downgrade() -> None:
    op.drop_table("confusion")
