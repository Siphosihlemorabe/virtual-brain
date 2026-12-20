import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient } from "@vb/api-client";
import { Card } from "@vb/ui";
import { useEffect, useState } from "react";

import { activeTabStreamId, onRecorderNews, tellBackground } from "./chrome-api";
import { WEB_URL } from "./config"; // where the questions and the Brain are shown (the quiz is in the web app)

// The side panel (F1-F3): the capture notice first, then Start / Quiz me / Stop for the tab you're on.
export function CapturePanel({ api }: { api: ApiClient }) {
  const queryClient = useQueryClient();
  const consent = useQuery({
    queryKey: ["consent"],
    queryFn: async () => (await api.GET("/v1/consent")).data!,
  });
  const accept = useMutation({
    mutationFn: async (version: string) => api.POST("/v1/consent", { body: { notice_version: version } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["consent"] }),
  });

  if (!consent.data) return null;
  if (!consent.data.accepted) {
    return (
      <Card title="Before you capture">
        <p className="mb-3 text-sm whitespace-pre-wrap">{consent.data.notice}</p>
        <button
          type="button"
          onClick={() => accept.mutate(consent.data.notice_version)}
          className="rounded-lg bg-slate-900 px-3 py-1 text-white"
        >
          I understand, and accept
        </button>
      </Card>
    );
  }
  return <Controls api={api} />;
}

function Controls({ api }: { api: ApiClient }) {
  const courses = useQuery({ queryKey: ["courses"], queryFn: async () => (await api.GET("/v1/courses")).data ?? [] });
  const [courseId, setCourseId] = useState<string>("");
  const [title, setTitle] = useState(`Live session ${new Date().toLocaleDateString()}`);
  const [capturing, setCapturing] = useState(false);
  // The feed (F26): what happened to each part of the lecture, in order. `quiz`: add a link to the lecture's quiz.
  const [events, setEvents] = useState<{ text: string; quiz?: boolean }[]>([]);
  const [lectureId, setLectureId] = useState<string | null>(null);
  const [screenshots, setScreenshots] = useState(0);
  const [courseQuizzes, setCourseQuizzes] = useState<{ id: string; question: string }[]>([]); // to ask about
  const [error, setError] = useState<string | null>(null);
  const chosenCourse = courseId || courses.data?.[0]?.id || "";

  useEffect(
    () =>
      onRecorderNews((message) => {
        const add = (text: string, quiz = false) => setEvents((e) => [...e, { text, quiz }]);
        if (message.type === "uploaded") {
          add(`Segment from ${clock(message.startS)} sent: transcribing…`);
        } else if (message.type === "upload-failed") {
          add(`Couldn't send a segment: ${message.error}`);
        } else if (message.type === "transcribed") {
          const at = clock(message.startS);
          const said = message.speechFound
            ? `Segment from ${at} transcribed: questions are on their way.`
            : `Segment from ${at}: no speech was heard, so there are no questions. Was the video playing?`;
          add(said);
        } else if (message.type === "transcription-failed") {
          add(`Segment from ${clock(message.startS)} couldn't be transcribed: ${message.error}`);
        } else if (message.type === "questions-ready") {
          const n = message.live;
          add(`Segment from ${clock(message.startS)}: ${n} question${n === 1 ? "" : "s"} ready.`, n > 0);
        } else if (message.type === "questions-failed") {
          add(`Segment from ${clock(message.startS)}: questions couldn't be prepared (${message.error}).`);
        } else if (message.type === "screenshot-read") {
          add(`Screenshot at ${clock(message.atS)}: ${KIND_WORDS[message.kind] ?? message.kind}.`);
        } else if (message.type === "course-quiz") {
          setCourseQuizzes((q) => [...q, { id: message.courseQuizId, question: message.question }]);
        } else if (message.type === "screenshot-kept") {
          setScreenshots((n) => n + 1);
        } else if (message.type === "screenshot-failed") {
          add(`Couldn't keep a screenshot: ${message.error}`);
        }
      }),
    [],
  );

  async function start() {
    setError(null);
    try {
      // Ask for the tab's audio first, so a refusal doesn't leave an empty lecture behind.
      const streamId = await activeTabStreamId();
      const { data: lecture } = await api.POST("/v1/courses/{course_id}/lectures", {
        params: { path: { course_id: chosenCourse } },
        body: { title },
      });
      tellBackground({ type: "start", streamId, lectureId: lecture!.id });
      setLectureId(lecture!.id);
      setCapturing(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e)); // the message itself, without "Error:" in front
    }
  }

  // F25: only a first try without a hint counts in the Brain (research §11.2); the learner says which it was.
  async function answerCourseQuiz(id: string, outcome: CourseQuizOutcome) {
    setCourseQuizzes((q) => q.filter((quiz) => quiz.id !== id)); // asked once
    const { data, error } = await api.POST("/v1/course-quizzes/{course_quiz_id}/answers", {
      params: { path: { course_quiz_id: id } },
      body: { outcome },
    });
    const said = error
      ? `Couldn't record how the quiz went.`
      : data?.counted
        ? `Counted in your Brain (${data.concepts} concept${data.concepts === 1 ? "" : "s"}).`
        : "Noted: it won't count in your Brain.";
    setEvents((e) => [...e, { text: said }]);
  }

  function stop() {
    tellBackground({ type: "stop" });
    setCapturing(false);
  }

  if (!courses.data) return null; // until the courses are known, Start couldn't know where to capture into
  if (courses.data.length === 0) {
    return (
      <Card title="Capture">
        <p className="text-sm">Create a course in the web app first ({WEB_URL}).</p>
      </Card>
    );
  }

  return (
    <Card title="Capture">
      {!capturing ? (
        <div className="space-y-2">
          <label className="block text-sm">
            Course
            <select
              value={chosenCourse}
              onChange={(e) => setCourseId(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-1"
            >
              {courses.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm">
            Lecture title
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-1"
            />
          </label>
          <button
            type="button"
            onClick={() => void start()}
            disabled={!chosenCourse || !title.trim()}
            className="rounded-lg bg-slate-900 px-3 py-1 text-white disabled:opacity-50"
          >
            Start
          </button>
        </div>
      ) : (
        <div className="space-y-2">
          <p className="font-semibold text-red-700">● Capturing this tab (you can still hear it)</p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => tellBackground({ type: "quiz-me" })}
              className="rounded-lg border border-slate-300 px-3 py-1"
            >
              Quiz me
            </button>
            <button
              type="button"
              onClick={() => tellBackground({ type: "screenshot" })}
              className="rounded-lg border border-slate-300 px-3 py-1"
            >
              Add screenshot
            </button>
            <button type="button" onClick={stop} className="rounded-lg bg-red-700 px-3 py-1 text-white">
              Stop
            </button>
          </div>
        </div>
      )}
      {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
      {screenshots > 0 && <p className="mt-3 text-sm">Screenshots kept: {screenshots}</p>}
      {courseQuizzes.map((quiz) => (
        <div key={quiz.id} className="mt-3 space-y-2 rounded-lg border border-slate-300 p-2 text-sm">
          <p className="font-semibold">How did this course quiz go?</p>
          <p>{quiz.question}</p>
          <div className="flex flex-wrap gap-2">
            {COURSE_QUIZ_OUTCOMES.map(([outcome, label]) => (
              <button
                key={outcome}
                type="button"
                onClick={() => void answerCourseQuiz(quiz.id, outcome)}
                className="rounded-lg border border-slate-300 px-2 py-1"
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      ))}
      <ul className="mt-3 space-y-1 text-sm">
        {events.map((event, i) => (
          <li key={i}>
            {event.text}
            {event.quiz && lectureId && (
              <>
                {" "}
                <a href={quizUrl(chosenCourse, lectureId)} target="_blank" rel="noreferrer" className="underline">
                  Open the quiz
                </a>
              </>
            )}
          </li>
        ))}
      </ul>
      {events.length > 0 && (
        <a href={WEB_URL} target="_blank" rel="noreferrer" className="mt-2 block text-sm underline">
          Open the questions in the web app
        </a>
      )}
    </Card>
  );
}

type CourseQuizOutcome = "right_first_try" | "wrong_first_try" | "hint_retry_or_skip";
const COURSE_QUIZ_OUTCOMES: [CourseQuizOutcome, string][] = [
  ["right_first_try", "Right first try, no hint"],
  ["wrong_first_try", "Wrong first try"],
  ["hint_retry_or_skip", "Used a hint, retried, or skipped"],
];

// How the screen reader's kinds read in the feed ("video" covers slides, diagrams and the speaker).
const KIND_WORDS: Record<string, string> = {
  video: "a slide",
  quiz: "a quiz",
  coding_exercise: "a coding exercise",
  other: "something else",
};

/** The web app, opened at this lecture's quiz (F26). */
function quizUrl(courseId: string, lectureId: string): string {
  return `${WEB_URL}/?course=${courseId}&lecture=${lectureId}`;
}

function clock(seconds: number): string {
  const s = Math.floor(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
