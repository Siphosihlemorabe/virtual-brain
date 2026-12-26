import { useQuery } from "@tanstack/react-query";
import type { ApiClient } from "@vb/api-client";
import { Card, MeCard } from "@vb/ui";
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
import { DeleteMyData } from "./privacy/DeleteMyData";
import { NoticeGate } from "./privacy/PrivacyNotice";
import { QuizPanel } from "./quiz/QuizPanel";
import { SpotTheError } from "./quiz/SpotTheError";
import { initialSelection } from "./selection";
import { Tabs } from "./Tabs";

type Tab = "study" | "lectures" | "notes";
const TABS: { id: Tab; label: string }[] = [
  { id: "study", label: "Study" },
  { id: "lectures", label: "Lectures" },
  { id: "notes", label: "Notes & library" },
];

// The page, once the privacy notice is accepted (F22): your courses, who you are, and deleting your data (F16) on the left; the chosen course on the right, in three tabs:
// Study (the Brain, today's reviews and "Spot the error"), Lectures (each lecture's quiz, progress, concepts and screenshots, and
// adding one), and Notes & library (your notes, and the course's material by exam domain).
export function App({ api }: { api: ApiClient }) {
  const [opened] = useState(() => initialSelection(window.location.search)); // a link from the side panel (F26)
  const [courseId, setCourseId] = useState<string | null>(opened.courseId);
  const [lectureId, setLectureId] = useState<string | null>(opened.lectureId);
  const [tab, setTab] = useState<Tab>(opened.lectureId ? "lectures" : "study");
  const courses = useQuery({
    queryKey: ["courses"],
    queryFn: async () => (await api.GET("/v1/courses")).data ?? [],
  });
  const course = courses.data?.find((c) => c.id === courseId);
  // A link can name a course that is gone (deleted, or not yours): say so, rather than show it empty.
  const missing = courses.isSuccess && courseId !== null && course === undefined;

  function chooseCourse(id: string) {
    setCourseId(id);
    setLectureId(null);
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-baseline gap-3 px-4 py-3">
          <h1 className="text-xl font-bold text-slate-900">Virtual Brain</h1>
          <p className="text-sm text-slate-500">what you know, and what to study next</p>
        </div>
      </header>
      <NoticeGate api={api}>
        <div className="mx-auto max-w-6xl gap-6 px-4 py-6 lg:grid lg:grid-cols-[20rem_minmax(0,1fr)]">
          <aside className="space-y-6">
            <CoursesPanel api={api} selectedId={courseId} onSelect={chooseCourse} />
            <MeCard api={api} />
            <DeleteMyData
              api={api}
              onDeleted={() => {
                setCourseId(null);
                setLectureId(null);
              }}
            />
          </aside>
          <main className="mt-6 min-w-0 lg:mt-0">
            {course ? (
              <>
                <h2 className="mb-3 text-2xl font-semibold text-slate-900">{course.name}</h2>
                <Tabs label="Course" tabs={TABS} current={tab} onChange={setTab}>
                  {tab === "study" && (
                    <>
                      <BrainPanel api={api} courseId={course.id} />
                      <QuizPanel key={`review-${course.id}`} api={api} reviewCourseId={course.id} />
                      <SpotTheError api={api} courseId={course.id} />
                    </>
                  )}
                  {tab === "lectures" && (
                    <>
                      <LecturesPanel
                        api={api}
                        courseId={course.id}
                        selectedLectureId={lectureId}
                        onSelect={setLectureId}
                      />
                      {lectureId && (
                        <>
                          <QuizPanel key={lectureId} api={api} lectureId={lectureId} />
                          <ProgressPanel api={api} lectureId={lectureId} />
                          <ConceptsPanel api={api} lectureId={lectureId} />
                          <ScreenshotsPanel api={api} lectureId={lectureId} />
                        </>
                      )}
                      <ImportForm api={api} courseId={course.id} onImported={(lecture) => setLectureId(lecture.id)} />
                    </>
                  )}
                  {tab === "notes" && (
                    <>
                      <NotesPanel api={api} courseId={course.id} selectedLectureId={lectureId} />
                      <LibraryPanel api={api} courseId={course.id} />
                    </>
                  )}
                </Tabs>
              </>
            ) : courseId !== null && courses.isPending ? null : (
              <Card title="Start here">
                {missing && <p className="mb-2 text-amber-800">That course isn't there any more.</p>}
                <p>
                  Choose a course on the left, or create one. Then record a lecture with the browser extension (or add a
                  transcript), and answer the questions it makes: the Brain learns what you know from your answers.
                </p>
              </Card>
            )}
          </main>
        </div>
      </NoticeGate>
    </div>
  );
}
