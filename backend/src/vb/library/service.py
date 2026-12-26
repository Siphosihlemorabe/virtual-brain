"""The study library (F29), built from the other modules' repositories (rule P2: this module has no tables).

Research §12.4: notes and material help most as sources for self-testing, not for rereading, so every section offers
practice first. Search is plain text for now; search by meaning waits until the production database is checked.
"""

import uuid
from collections.abc import Iterable

from sqlalchemy.orm import Session

from vb.capture import repository as capture
from vb.capture.schemas import Screenshot
from vb.courses import repository as courses
from vb.courses.schemas import Concept, Course, Lecture, Segment
from vb.learning import repository as learning
from vb.library.schemas import Library, LibraryConcept, LibrarySection, LibrarySlide, Passage, SearchResult
from vb.notes import repository as notes
from vb.notes.schemas import Note
from vb.quiz import repository as quiz

PASSAGE_WORDS = 60
SNIPPET_CHARS = 200
MAX_RESULTS = 50
OUTSIDE = "outside"


def build_library(session: Session, learner_id: uuid.UUID, course: Course) -> Library:
    concepts = courses.concepts_for(session, course.id)
    domains = courses.concept_domains(session, course.id) if course.exam_code else {}
    lectures = {lec.id: lec for lec in courses.lectures_for(session, course.id)}
    segments = {s.id: s for lec in lectures.values() for s in courses.segments_for(session, lec.id)}
    all_notes = notes.notes_for_course(session, course.id)
    counts = quiz.live_counts_by_concept(session, [c.id for c in concepts])

    groups: dict[str, list[Concept]] = {}
    titles: dict[str, tuple[str, float | None]] = {}
    for concept in concepts:
        if course.exam_code:
            code, name, weight = domains.get(concept.id, (OUTSIDE, "Outside the exam outline", None))
            key, titles[code] = code, (name, weight)
        else:
            key, titles[str(concept.id)] = str(concept.id), (concept.name, None)
        groups.setdefault(key, []).append(concept)
    order = sorted(groups, key=lambda k: (k == OUTSIDE, k)) if course.exam_code else list(groups)

    sections = []
    for key in order:
        members = groups[key]
        taught_in = [segments[c.first_segment_id] for c in members if c.first_segment_id in segments]
        lecture_ids = {s.lecture_id for s in taught_in}
        title, weight = titles[key]
        sections.append(
            LibrarySection(
                key=key,
                title=title,
                weight=weight,
                concepts=[_concept(session, learner_id, c) for c in members],
                passages=[_passage(s, lectures[s.lecture_id]) for s in _unique(taught_in)],
                slides=[_slide(s) for seg in _unique(taught_in) for s in _segment_slides(session, seg, segments)],
                notes=[n for n in all_notes if n.lecture_id in lecture_ids],
                questions=sum(counts.get(c.id, 0) for c in members),
            )
        )
    return Library(
        grouped_by="domain" if course.exam_code else "concept",
        sections=sections,
        course_notes=[n for n in all_notes if n.lecture_id is None],
    )


def section_concepts(
    session: Session, course: Course, domain: str | None, concept: uuid.UUID | None
) -> list[uuid.UUID]:
    """The concepts of one library section: an exam domain's (or "outside"), or a single concept."""
    concepts = courses.concepts_for(session, course.id)
    if concept is not None:
        return [c.id for c in concepts if c.id == concept]
    domains = courses.concept_domains(session, course.id)
    return [c.id for c in concepts if domains.get(c.id, (OUTSIDE,))[0] == domain]


def search(session: Session, course: Course, query: str) -> list[SearchResult]:
    """Plain-text search across the course's transcripts, notes and slide text, case-insensitive."""
    wanted = query.casefold().strip()
    results: list[SearchResult] = []
    lectures = courses.lectures_for(session, course.id)
    for lecture in lectures:
        for segment in courses.segments_for(session, lecture.id):
            for line in segment.lines:
                if wanted in line.text.casefold():
                    results.append(
                        SearchResult(
                            kind="transcript",
                            lecture_id=lecture.id,
                            lecture_title=lecture.title,
                            at_s=line.start,
                            text=_trim(line.text),
                        )
                    )
        for shot in capture.screenshots_for(session, lecture.id):
            if shot.text and wanted in shot.text.casefold():
                results.append(
                    SearchResult(
                        kind="slide",
                        lecture_id=lecture.id,
                        lecture_title=lecture.title,
                        at_s=shot.at_s,
                        text=_trim(shot.text),
                    )
                )
    titles = {lec.id: lec.title for lec in lectures}
    for note in notes.notes_for_course(session, course.id):
        if wanted in note.text.casefold():
            title = titles.get(note.lecture_id) if note.lecture_id else None
            results.append(
                SearchResult(
                    kind="note", lecture_id=note.lecture_id, lecture_title=title, at_s=note.at_s, text=_trim(note.text)
                )
            )
    return results[:MAX_RESULTS]


def _concept(session: Session, learner_id: uuid.UUID, concept: Concept) -> LibraryConcept:
    state = learning.get_state(session, learner_id, concept.id)
    return LibraryConcept(
        id=concept.id, name=concept.name, summary=concept.summary, mastery=state.p_mastery if state else None
    )


def _passage(segment: Segment, lecture: Lecture) -> Passage:
    words = " ".join(line.text for line in segment.lines).split()
    text = " ".join(words[:PASSAGE_WORDS]) + (" …" if len(words) > PASSAGE_WORDS else "")
    return Passage(lecture_id=lecture.id, lecture_title=lecture.title, at_s=segment.start_s, text=text)


def _segment_slides(session: Session, segment: Segment, segments: dict[uuid.UUID, Segment]) -> list[Screenshot]:
    """Screenshots taken during the segment: after the previous segment's end, up to its own end (as in F21)."""
    if segment.end_s is None:
        return []
    earlier = [
        s.end_s
        for s in segments.values()
        if s.lecture_id == segment.lecture_id and s.position < segment.position and s.end_s is not None
    ]
    return capture.screenshots_between(session, segment.lecture_id, max(earlier, default=None), segment.end_s)


def _slide(shot: Screenshot) -> LibrarySlide:
    return LibrarySlide(id=shot.id, lecture_id=shot.lecture_id, at_s=shot.at_s)


def _unique(segments: Iterable[Segment]) -> list[Segment]:
    return list({s.id: s for s in segments}.values())


def _trim(text: str) -> str:
    return text if len(text) <= SNIPPET_CHARS else text[: SNIPPET_CHARS - 1] + "…"


__all__ = ["Note", "build_library", "search", "section_concepts"]
