import type { ApiClient } from "@vb/api-client";
import { MeCard } from "@vb/ui";
import { useState } from "react";

import { ConceptsPanel } from "./agents/ConceptsPanel";
import { ProgressPanel } from "./agents/ProgressPanel";
import { BrainPanel } from "./brain/BrainPanel";
import { ScreenshotsPanel } from "./capture/ScreenshotsPanel";
import { CoursesPanel } from "./courses/CoursesPanel";
import { ImportForm } from "./courses/ImportForm";
import { LecturesPanel } from "./courses/LecturesPanel";
import { LibraryPanel } from "./library/LibraryPanel";
import { NotesPanel } from "./notes/NotesPanel";
import { QuizPanel } from "./quiz/QuizPanel";
import { initialSelection } from "./selection";

// The page: who you are, your courses, and (for the chosen course) importing and reading lectures; for the
// chosen lecture, how its questions are coming along, the quiz, the concepts it taught, and its screenshots.
export function App({ api }: { api: ApiClient }) {
  const [opened] = useState(() => initialSelection(window.location.search)); // a link from the side panel (F26)
  const [courseId, setCourseId] = useState<string | null>(opened.courseId);
  const [lectureId, setLectureId] = useState<string | null>(opened.lectureId);

  function chooseCourse(id: string) {
    setCourseId(id);
    setLectureId(null);
  }

  return (
    <main className="mx-auto max-w-2xl space-y-6 p-8">
      <h1 className="text-2xl font-bold text-slate-900">Virtual Brain</h1>
      <MeCard api={api} />
      <CoursesPanel api={api} selectedId={courseId} onSelect={chooseCourse} />
      {courseId && (
        <>
          <BrainPanel api={api} courseId={courseId} />
          <QuizPanel key={`review-${courseId}`} api={api} reviewCourseId={courseId} />
          <LibraryPanel api={api} courseId={courseId} />
          <ImportForm api={api} courseId={courseId} onImported={(lecture) => setLectureId(lecture.id)} />
          <LecturesPanel api={api} courseId={courseId} selectedLectureId={lectureId} onSelect={setLectureId} />
          <NotesPanel api={api} courseId={courseId} selectedLectureId={lectureId} />
          {lectureId && (
            <>
              <ProgressPanel api={api} lectureId={lectureId} />
              <QuizPanel key={lectureId} api={api} lectureId={lectureId} />
              <ConceptsPanel api={api} lectureId={lectureId} />
              <ScreenshotsPanel api={api} lectureId={lectureId} />
            </>
          )}
        </>
      )}
    </main>
  );
}
