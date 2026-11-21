"""Create the prerequisite table: "concept requires requires_id" links between concepts (F4).

Revision: 0015 (after 0014)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "prerequisite",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("concept_id", sa.Uuid(), nullable=False),
        sa.Column("requires_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.ForeignKeyConstraint(["concept_id"], ["concept.id"], name="fk_prerequisite_concept_id_concept"),
        sa.ForeignKeyConstraint(["requires_id"], ["concept.id"], name="fk_prerequisite_requires_id_concept"),
        sa.PrimaryKeyConstraint("id", name="pk_prerequisite"),
        sa.UniqueConstraint("concept_id", "requires_id", name="uq_prerequisite_concept_id_requires_id"),
    )


def downgrade() -> None:
    op.drop_table("prerequisite")
