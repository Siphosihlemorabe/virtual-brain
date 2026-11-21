"""Seed data for local development, so every fresh start looks the same. Safe to run any number of times.

Run:  uv run python -m vb.seed   (from backend/), or let tools/dev.py run it.
Seeds: the dev learner, and the official exam outlines in courses/skeletons/ (F18).
"""

from sqlalchemy.orm import Session

from vb.accounts.repository import get_or_create_learner_by_email
from vb.core.config import Settings, get_settings
from vb.core.db import session_maker, unit_of_work
from vb.courses import skeletons
from vb.courses.repository import ensure_exam_skeleton


def seed(session: Session, settings: Settings) -> list[str]:
    """Create whatever is missing; return a line per item, for the console."""
    learner = get_or_create_learner_by_email(session, settings.dev_learner_email, display_name="Dev learner")
    lines = [f"dev learner: {learner.email} ({learner.id})"]
    for data in skeletons.load_all():
        added = ensure_exam_skeleton(session, data)
        lines.append(f"exam outline {data['code']}: {'added' if added else 'already there'}")
    return lines


def main() -> None:
    with unit_of_work(session_maker()) as session:
        for line in seed(session, get_settings()):
            print(f"seeded {line}")


if __name__ == "__main__":
    main()
