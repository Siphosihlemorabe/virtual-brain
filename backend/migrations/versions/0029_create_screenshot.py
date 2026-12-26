"""Create the screenshot table: pictures of the captured tab, kept until the learner deletes them (F21).

Revision: 0029 (after 0028)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

import sqlalchemy as sa
from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "screenshot",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lecture_id", sa.Uuid(), nullable=False),
        sa.Column("at_s", sa.Float(), nullable=False),
        sa.Column("trigger", sa.String(10), nullable=False),
        sa.Column("content_type", sa.String(50), nullable=False),
        sa.Column("image_key", sa.String(200), nullable=False),
        sa.ForeignKeyConstraint(["lecture_id"], ["lecture.id"], name="fk_screenshot_lecture_id_lecture"),
        sa.PrimaryKeyConstraint("id", name="pk_screenshot"),
    )


def downgrade() -> None:
    op.drop_table("screenshot")
