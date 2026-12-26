"""F6: the evaluation set itself is sound, and the code checks catch exactly the faults they should (no model).

The real quality bar, with the real model's blind solve, is test_f6_quality_bar.py (opt-in).
"""

from collections import Counter

from sqlalchemy.orm import Session

from vb.agents.evaluation import FAULTS, load_set, score
from vb.agents.reviewer import LETTERS
from vb.agents.schemas import BlindSolveReply
from vb.core.jobs.runner import JobContext
from vb.llm.fake import FakeProvider

EVAL_SET = load_set()


def in_order(n: int) -> list[int]:
    return list(range(n))  # no shuffling, so the fake's letters line up with the Tutor's options


def test_f6_every_planted_fault_type_appears_at_least_twice_next_to_good_questions() -> None:
    faults = Counter(q.fault for t in EVAL_SET.transcripts for q in t.questions)
    assert set(faults) - {None} == set(FAULTS)
    assert all(faults[f] >= 2 for f in FAULTS)
    assert faults[None] >= sum(faults[f] for f in FAULTS)  # at least as many good questions as bad ones


def test_f6_the_correct_option_is_not_always_in_the_same_place() -> None:
    positions = {q.question.key_index for t in EVAL_SET.transcripts for q in t.questions}
    assert positions == {0, 1, 2, 3}


def test_f6_code_catches_its_faults_and_leaves_the_rest_to_the_blind_solve(session: Session, ctx: JobContext) -> None:
    # A blind solver that always agrees with the key: whatever is still flagged was caught by code alone.
    reaching_blind = [
        q for t in EVAL_SET.transcripts for q in t.questions if q.fault is None or FAULTS[q.fault] == "blind"
    ]
    agree = [
        BlindSolveReply(answer=LETTERS[q.question.key_index], supported=[LETTERS[q.question.key_index]], reason="")
        for q in reaching_blind
    ]
    provider = FakeProvider({BlindSolveReply: [reply.model_dump_json() for reply in agree]})

    report = score(ctx, provider, EVAL_SET, shuffle=in_order)

    for result in report.results:
        if result.fault and FAULTS[result.fault] == "code":
            assert result.flagged and not result.solved_blind, result.case_id  # caught without a model call
        else:
            assert result.solved_blind and not result.flagged, result.case_id  # clean in code: a real test of blind
    assert len(provider.calls) == len(reaching_blind)
