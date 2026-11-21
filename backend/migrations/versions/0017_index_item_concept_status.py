"""Index item by (concept_id, status): the live questions for a concept.

Revision: 0017 (after 0016)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_item_concept_id_status", "item", ["concept_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_item_concept_id_status", table_name="item")
