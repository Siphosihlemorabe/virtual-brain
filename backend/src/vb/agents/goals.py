"""The learner's goal (F27), written out for the Planner and the Tutor. Only ever text for the model: the goal
never reaches marking, the Brain or scheduling rules (AI rule 1)."""

from vb.courses.schemas import Goal

LEVELS = {"new": "new to it", "some": "some experience", "experienced": "experienced"}


def goal_text(goal: Goal | None, exam_code: str | None) -> str:
    """One or two sentences, e.g. "Skill: Python for data analysis. Starting level: some experience." """
    if goal is None:
        return "No goal given."
    if goal.reason == "certificate":
        outline = f" (exam outline {exam_code})" if exam_code else " (no exam outline loaded)"
        when = f", exam on {goal.target_date.isoformat()}" if goal.target_date else ""
        what = f"Certificate: {goal.topic}{outline}{when}."
    else:
        when = f", by {goal.target_date.isoformat()}" if goal.target_date else ""
        what = f"Skill: {goal.topic}{when}."
    return f"{what} Starting level: {LEVELS[goal.level]}."
