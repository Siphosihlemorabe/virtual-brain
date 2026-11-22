"""Index attempt by (learner_id, answered_at): rebuilding a learner's Brain, and their history.

Revision: 0022 (after 0021)
Rules: one table change per migration; never drop or rename a column (docs/design/database.md §2).
"""

from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_attempt_learner_id_answered_at", "attempt", ["learner_id", "answered_at"])


def downgrade() -> None:
    op.drop_index("ix_attempt_learner_id_answered_at", table_name="attempt")
