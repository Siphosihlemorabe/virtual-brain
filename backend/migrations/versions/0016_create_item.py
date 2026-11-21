"""Create the item table: questions, checked by the Reviewer before use (F5, F6).

Revision: 0016 (after 0015)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "item",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("concept_id", sa.Uuid(), nullable=False),
        sa.Column("segment_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("key_index", sa.Integer(), nullable=False),
        sa.Column("cited_start_s", sa.Float(), nullable=True),
        sa.Column("cited_end_s", sa.Float(), nullable=True),
        sa.Column("cited_quote", sa.Text(), nullable=False),
        sa.Column("distractor_concepts", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("review_log", sa.JSON(), nullable=False),
        sa.Column("prompt_version", sa.String(100), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.ForeignKeyConstraint(["concept_id"], ["concept.id"], name="fk_item_concept_id_concept"),
        sa.ForeignKeyConstraint(["segment_id"], ["segment.id"], name="fk_item_segment_id_segment"),
        sa.PrimaryKeyConstraint("id", name="pk_item"),
    )


def downgrade() -> None:
    op.drop_table("item")
