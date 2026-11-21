"""Create the segment table.

Revision: 0012 (after 0011)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "segment",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lecture_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("start_s", sa.Float(), nullable=True),
        sa.Column("end_s", sa.Float(), nullable=True),
        sa.Column("transcript", sa.JSON(), nullable=False),
        sa.Column("transcriber", sa.String(50), nullable=False),
        sa.ForeignKeyConstraint(["lecture_id"], ["lecture.id"], name="fk_segment_lecture_id_lecture"),
        sa.PrimaryKeyConstraint("id", name="pk_segment"),
    )


def downgrade() -> None:
    op.drop_table("segment")
