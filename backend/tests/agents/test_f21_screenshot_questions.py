"""F21: questions can rest on a screenshot. The Tutor sees only the segment's own screenshots (research §11.1: giving
the model every frame makes questions worse); a question resting on one is solved blind from that screenshot alone,
and stored as image-based, pointing at it."""

from collections.abc import Callable
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from vb.agents.pipeline import process_segment_handler
from vb.agents.reviewer import review
from vb.agents.schemas import BlindSolveReply, DraftQuestion, PlannerReply, ProposedConcept, TutorReply
from vb.agents.screenshots import SegmentShot, segment_shots
from vb.capture import repository as screenshots
from vb.capture.images import FolderImageStore
from vb.capture.schemas import Screenshot
from vb.core.jobs import repository as jobs
from vb.core.jobs.runner import JobContext, run_job
from vb.courses.repository import find_or_create_concept
from vb.courses.schemas import Course, Segment
from vb.llm.fake import FakeProvider
from vb.quiz.repository import items_for_segment

NewSegment = Callable[..., tuple[Course, Segment]]
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
SHARED = "Shared responsibility model"
OPTIONS = ["AWS", "The customer", "Both equally", "Neither"]

PLAN = PlannerReply(
    concepts=[ProposedConcept(name=SHARED, summary="Who secures what.", lines=[0, 1, 3], task_statement="2.1")],
    prerequisites=[],
)
FROM_TRANSCRIPT = DraftQuestion(
    concept=SHARED,
    question="Under the shared responsibility model, who secures the hardware that runs the cloud?",
    options=OPTIONS,
    key_index=0,
    quote="AWS is responsible for security of the cloud: the hardware, the network and the facilities",
    option_concepts=[None] * 4,
)
FROM_SCREENSHOT = DraftQuestion(  # the slide says it; the speaker didn't
    concept=SHARED,
    question="According to the slide, who patches the guest operating system?",
    options=["AWS", "The customer", "Both equally", "Neither"],
    key_index=1,
    quote="Guest OS patching: customer",
    option_concepts=[None] * 4,
    screenshot="S2",
)


def reverse(n: int) -> list[int]:
    return list(range(n))[::-1]  # original option 0 is shown as letter D


def blind(letter: str) -> str:
    return BlindSolveReply(answer=letter, supported=[letter], reason="From the evidence.").model_dump_json()


@pytest.fixture(autouse=True)
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FolderImageStore:
    folder_store = FolderImageStore(tmp_path)
    monkeypatch.setattr("vb.agents.screenshots.image_store", lambda: folder_store)
    return folder_store


def add_shots(session: Session, store: FolderImageStore, segment: Segment, *times: float) -> list[Screenshot]:
    return [
        screenshots.add_screenshot(session, segment.lecture_id, t, "auto", "image/png", store.put(PNG, "image/png"))
        for t in times
    ]


def run(session: Session, segment: Segment, provider: FakeProvider) -> None:
    job = jobs.enqueue(session, "process_segment", {"segment_id": str(segment.id)})
    run_job(session, job.id, {"process_segment": process_segment_handler(provider, shuffle=reverse)})


def test_f21_a_segment_gets_only_its_own_screenshots_labelled_with_their_times(
    session: Session, store: FolderImageStore, new_segment: NewSegment
) -> None:
    _, segment = new_segment()  # its transcript runs from 0:00 to 0:26
    add_shots(session, store, segment, 20.0, 3.0, 95.0)  # 95 s is after this segment: it waits for the next one
    shots = segment_shots(session, segment)
    assert [(s.label, s.at_s) for s in shots] == [("S1", 3.0), ("S2", 20.0)]
    assert [s.image.label for s in shots] == ["Screenshot S1 (at 0:03)", "Screenshot S2 (at 0:20)"]


def test_f21_the_tutor_is_shown_the_screenshots_and_the_planner_is_not(
    session: Session, store: FolderImageStore, new_segment: NewSegment
) -> None:
    _, segment = new_segment()
    add_shots(session, store, segment, 3.0, 20.0)
    provider = FakeProvider(
        {
            PlannerReply: PLAN.model_dump_json(),
            TutorReply: TutorReply(questions=[FROM_TRANSCRIPT]).model_dump_json(),
            BlindSolveReply: blind("D"),
        }
    )
    run(session, segment, provider)
    planner, tutor, blind_solve = provider.images
    assert planner == []  # concepts still come from the transcript's lines
    assert tutor == ["Screenshot S1 (at 0:03)", "Screenshot S2 (at 0:20)"]
    assert blind_solve == []  # a transcript question is solved from its quote, as before
    assert "S1 at 0:03" in provider.calls[1][1] and "S2 at 0:20" in provider.calls[1][1]


def test_f21_without_screenshots_the_tutor_is_told_there_are_none(session: Session, new_segment: NewSegment) -> None:
    _, segment = new_segment()
    provider = FakeProvider(
        {
            PlannerReply: PLAN.model_dump_json(),
            TutorReply: TutorReply(questions=[FROM_TRANSCRIPT]).model_dump_json(),
            BlindSolveReply: blind("D"),
        }
    )
    run(session, segment, provider)
    assert provider.images[1] == [] and "Screenshots of this segment:\nnone" in provider.calls[1][1]
    [item] = items_for_segment(session, segment.id)
    assert item.screenshot_id is None and item.status == "live"


def test_f21_a_question_resting_on_a_screenshot_is_solved_from_that_screenshot_alone(
    session: Session, store: FolderImageStore, new_segment: NewSegment
) -> None:
    _, segment = new_segment()
    _, second = add_shots(session, store, segment, 3.0, 20.0)
    provider = FakeProvider(
        {
            PlannerReply: PLAN.model_dump_json(),
            TutorReply: TutorReply(questions=[FROM_SCREENSHOT]).model_dump_json(),
            BlindSolveReply: blind("C"),  # shown reversed, "The customer" (option 1) is letter C
        }
    )
    run(session, segment, provider)

    system, user = provider.calls[2]
    assert provider.images[2] == ["Screenshot S2 (at 0:20)"]  # that screenshot, and nothing else
    assert "screenshot" in system.lower()
    assert FROM_SCREENSHOT.quote not in user  # alone: not the Tutor's reading of it either
    [item] = items_for_segment(session, segment.id)
    assert (item.status, item.screenshot_id) == ("live", second.id)  # image-based, pointing at its screenshot
    assert (item.cited_start_s, item.cited_end_s) == (20.0, 20.0)  # "rewatch" goes to the moment it was taken


def test_f21_a_screenshot_that_does_not_exist_is_flagged_without_a_model_call(
    session: Session, ctx: JobContext, store: FolderImageStore, new_segment: NewSegment
) -> None:
    course, segment = new_segment()
    concept, _ = find_or_create_concept(session, course.id, SHARED, "Who secures what.", segment.id)
    add_shots(session, store, segment, 3.0)
    provider = FakeProvider({})  # any model call would fail: none is expected
    shots: list[SegmentShot] = segment_shots(session, segment)
    result = review(ctx, provider, FROM_SCREENSHOT, segment, [concept], [concept], screenshots=shots)
    assert result.problems == ["the question rests on screenshot S2, which this segment doesn't have"]
    assert provider.calls == []
