import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient, LectureFitView } from "@vb/api-client";
import { Card } from "@vb/ui";
import { useEffect, useRef, useState } from "react";

import { SEGMENT_SECONDS } from "./capture/session";
import { activeTabStreamId, onRecorderNews, onTabSwitched, tellBackground } from "./chrome-api";
import { WEB_URL } from "./config"; // where the questions and the Brain are shown (the quiz is in the web app)

// The side panel (F1-F3): the capture notice first, then Start / Quiz me / Stop for the tab you're on.
export function CapturePanel({ api, now = Date.now }: { api: ApiClient; now?: () => number }) {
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
  return <Controls api={api} now={now} />;
}

function Controls({ api, now }: { api: ApiClient; now: () => number }) {
  const courses = useQuery({ queryKey: ["courses"], queryFn: async () => (await api.GET("/v1/courses")).data ?? [] });
  const [courseId, setCourseId] = useState<string>("");
  const [title, setTitle] = useState(`Live session ${new Date().toLocaleDateString()}`);
  const [capturing, setCapturing] = useState(false);
  // The feed (F26): what happened to each part of the lecture, in order. `quiz`: add a link to the lecture's quiz.
  const [events, setEvents] = useState<{ text: string; quiz?: boolean }[]>([]);
  const [lectureId, setLectureId] = useState<string | null>(null);
  // F30: one tab (the default) or several; each recorded tab is its own lecture in one study session.
  const [mode, setMode] = useState<"one" | "several">("one");
  const [studySession, setStudySession] = useState<string | null>(null);
  const [currentTab, setCurrentTab] = useState<number | null>(null);
  const [askTab, setAskTab] = useState<number | null>(null); // switched to a tab that isn't recorded
  const [iconClick, setIconClick] = useState<{ tabId: number; n: number } | null>(null);
  const tabLectures = useRef(new Map<number, string>()); // tab → its lecture
  const offsets = useRef(new Map<string, number>()); // lecture → seconds recorded before it was paused
  const [screenshots, setScreenshots] = useState(0);
  const [courseQuizzes, setCourseQuizzes] = useState<{ id: string; question: string }[]>([]); // to ask about
  // F28: once a lecture's first questions are ready, check whether it looks different from its course.
  const [fitChecks, setFitChecks] = useState(0);
  const [fitAsked, setFitAsked] = useState(false);
  const [fitQuestion, setFitQuestion] = useState<FitView | null>(null);
  const [moveTo, setMoveTo] = useState("");
  const [newCourse, setNewCourse] = useState("");
  const [error, setError] = useState<string | null>(null);
  // What happens next, in words (found in a real session, 26 Dec: after Start, and after Stop, nothing said so).
  const [partStartedAt, setPartStartedAt] = useState(0); // when the part being recorded began (the panel's clock)
  const [firstPart, setFirstPart] = useState(true);
  const [sendingNow, setSendingNow] = useState(false); // Quiz me pressed: this part is on its way
  const [stopped, setStopped] = useState(false);
  const [lastSent, setLastSent] = useState(true); // after Stop: has the last part arrived (or failed)?
  const [inProgress, setInProgress] = useState(0); // parts sent whose questions aren't done yet
  const [ready, setReady] = useState(0); // questions ready so far in this recording
  const [, redraw] = useState(0);
  const chosenCourse = courseId || courses.data?.[0]?.id || "";

  useEffect(
    () =>
      onRecorderNews((message) => {
        const add = (text: string, quiz = false) => setEvents((e) => [...e, { text, quiz }]);
        const finished = () => setInProgress((n) => Math.max(0, n - 1));
        if (message.type === "uploaded") {
          add(`Segment from ${clock(message.startS)} sent: transcribing…`);
          setPartStartedAt(now());
          setFirstPart(false);
          setSendingNow(false);
          setLastSent(true);
          setInProgress((n) => n + 1);
        } else if (message.type === "upload-failed") {
          add(`Couldn't send a segment: ${message.error}`);
          setSendingNow(false);
          setLastSent(true);
        } else if (message.type === "transcribed") {
          if (!message.speechFound) finished();
          const at = clock(message.startS);
          const said = message.speechFound
            ? `Segment from ${at} transcribed: questions are on their way.`
            : `Segment from ${at}: no speech was heard, so there are no questions. Was the video playing?`;
          add(said);
        } else if (message.type === "transcription-failed") {
          finished();
          add(`Segment from ${clock(message.startS)} couldn't be transcribed: ${message.error}`);
        } else if (message.type === "questions-ready") {
          const n = message.live;
          add(`Segment from ${clock(message.startS)}: ${n} question${n === 1 ? "" : "s"} ready.`, n > 0);
          finished();
          setReady((r) => r + n);
          setFitChecks((c) => c + 1);
        } else if (message.type === "questions-failed") {
          finished();
          add(`Segment from ${clock(message.startS)}: questions couldn't be prepared (${message.error}).`);
        } else if (message.type === "screenshot-read") {
          add(`Screenshot at ${clock(message.atS)}: ${KIND_WORDS[message.kind] ?? message.kind}.`);
        } else if (message.type === "paused") {
          offsets.current.set(message.lectureId, message.elapsedS);
        } else if (message.type === "icon-clicked") {
          setIconClick((c) => ({ tabId: message.tabId, n: (c?.n ?? 0) + 1 }));
        } else if (message.type === "course-quiz") {
          setCourseQuizzes((q) => [...q, { id: message.courseQuizId, question: message.question }]);
        } else if (message.type === "screenshot-kept") {
          setScreenshots((n) => n + 1);
        } else if (message.type === "screenshot-failed") {
          add(`Couldn't keep a screenshot: ${message.error}`);
        }
      }),
    [now],
  );

  // While recording, the countdown to the next part is redrawn every second.
  useEffect(() => {
    if (!capturing) return;
    const timer = window.setInterval(() => redraw((n) => n + 1), 1000);
    return () => window.clearInterval(timer);
  }, [capturing]);

  useEffect(() => {
    if (fitChecks === 0 || fitAsked || !lectureId) return;
    setFitAsked(true); // checked once per lecture
    void api.GET("/v1/lectures/{lecture_id}/fit", { params: { path: { lecture_id: lectureId } } }).then(({ data }) => {
      if (data?.ask_learner) {
        setFitQuestion(data);
        setMoveTo(data.other_courses[0]?.id ?? "");
      }
    });
  }, [api, fitChecks, fitAsked, lectureId]);

  // F28: where the lecture belongs, in the learner's words. Nothing moves until they answer.
  async function answerFit(choice: "keep" | "move" | "new_course") {
    if (!lectureId || !fitQuestion) return;
    const body =
      choice === "move"
        ? { choice, course_id: moveTo }
        : choice === "new_course"
          ? { choice, new_course_name: newCourse }
          : { choice };
    const { error } = await api.POST("/v1/lectures/{lecture_id}/fit-answer", {
      params: { path: { lecture_id: lectureId } },
      body,
    });
    const target = fitQuestion.other_courses.find((c) => c.id === moveTo)?.name ?? "the other course";
    const said = error
      ? "Couldn't move the lecture."
      : choice === "keep"
        ? `Kept in ${fitQuestion.course_name}.`
        : choice === "move"
          ? `Moved to ${target}.`
          : `Moved to a new course, ${newCourse}.`;
    setEvents((e) => [...e, { text: said }]);
    if (!error) setFitQuestion(null);
  }

  // F30, several tabs: a switch to a tab that isn't being recorded asks to record it.
  useEffect(
    () =>
      onTabSwitched((tabId) => {
        if (capturing && mode === "several" && tabId !== currentTab) setAskTab(tabId);
        else setAskTab(null);
      }),
    [capturing, mode, currentTab],
  );

  // F30, several tabs: the icon (or shortcut) on another tab records that tab; the current one is paused.
  useEffect(() => {
    if (!iconClick || !capturing || mode !== "several" || iconClick.tabId === currentTab) return;
    void (async () => {
      try {
        const { streamId, tabId } = await activeTabStreamId();
        let lecture = tabLectures.current.get(tabId);
        if (!lecture) {
          const { data } = await api.POST("/v1/courses/{course_id}/lectures", {
            params: { path: { course_id: chosenCourse } },
            body: { title: `${title} · tab ${tabLectures.current.size + 1}`, study_session_id: studySession },
          });
          lecture = data!.id;
          tabLectures.current.set(tabId, lecture);
        }
        tellBackground({ type: "start", streamId, lectureId: lecture, offsetS: offsets.current.get(lecture) ?? 0 });
        setCurrentTab(tabId);
        setLectureId(lecture);
        setAskTab(null);
        setEvents((e) => [
          ...e,
          { text: "Now recording this tab. The other tab is paused; switch back and click the icon to resume it." },
        ]);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      }
    })();
  }, [api, iconClick]); // eslint-disable-line react-hooks/exhaustive-deps -- runs once per click

  async function start() {
    setError(null);
    try {
      // Ask for the tab's audio first, so a refusal doesn't leave an empty lecture behind.
      const { streamId, tabId } = await activeTabStreamId();
      const { data: sitting } = await api.POST("/v1/study-sessions");
      const { data: lecture } = await api.POST("/v1/courses/{course_id}/lectures", {
        params: { path: { course_id: chosenCourse } },
        body: { title, study_session_id: sitting?.id ?? null },
      });
      tellBackground({ type: "start", streamId, lectureId: lecture!.id, offsetS: 0 });
      tabLectures.current = new Map([[tabId, lecture!.id]]);
      offsets.current = new Map();
      setStudySession(sitting?.id ?? null);
      setCurrentTab(tabId);
      setLectureId(lecture!.id);
      setPartStartedAt(now());
      setFirstPart(true);
      setSendingNow(false);
      setStopped(false);
      setInProgress(0);
      setReady(0);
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
    setStopped(true);
    setLastSent(false); // the recorder sends what was recorded since the last part
  }

  function quizMe() {
    tellBackground({ type: "quiz-me" });
    setSendingNow(true);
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
          <fieldset className="text-sm">
            <legend>Record</legend>
            <label className="mr-3 inline-flex items-center gap-1">
              <input type="radio" checked={mode === "one"} onChange={() => setMode("one")} />
              One tab
            </label>
            <label className="inline-flex items-center gap-1">
              <input type="radio" checked={mode === "several"} onChange={() => setMode("several")} />
              Several tabs
            </label>
          </fieldset>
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
            <button type="button" onClick={quizMe} className="rounded-lg border border-slate-300 px-3 py-1">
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
          <p className="text-sm text-slate-700">
            {sendingNow
              ? "Sending this part now: its questions come next."
              : `${firstPart ? "First" : "Next"} questions in ${clock(
                  Math.max(0, SEGMENT_SECONDS - (now() - partStartedAt) / 1000),
                )}, or press Quiz me to get them now.`}
          </p>
        </div>
      )}
      {stopped && !capturing && (
        <p className="mt-3 rounded-lg border border-slate-300 bg-slate-50 p-2 text-sm">
          {!lastSent ? (
            "Stopped. Sending the last part…"
          ) : inProgress > 0 ? (
            <>
              Stopped. Turning what you heard into questions: transcribing takes a few minutes on this computer. You can
              close this panel; the questions will be in the web app under Lectures.
            </>
          ) : ready > 0 ? (
            <>
              {`All done: ${ready} question${ready === 1 ? "" : "s"} ready.`}{" "}
              {lectureId && (
                <a href={quizUrl(chosenCourse, lectureId)} target="_blank" rel="noreferrer" className="underline">
                  Open the quiz
                </a>
              )}
            </>
          ) : (
            "Done, but no questions this time: see above for why."
          )}
        </p>
      )}
      {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
      {askTab !== null && (
        <p className="mt-3 rounded-lg border border-amber-300 bg-amber-50 p-2 text-sm">
          Record this tab too? Click the Virtual Brain icon or press Alt+Shift+V.
        </p>
      )}
      {screenshots > 0 && <p className="mt-3 text-sm">Screenshots kept: {screenshots}</p>}
      {fitQuestion && (
        <div className="mt-3 space-y-2 rounded-lg border border-amber-300 bg-amber-50 p-2 text-sm">
          <p>
            This looks different from {fitQuestion.course_name}: {fitQuestion.reason}
          </p>
          <button type="button" onClick={() => void answerFit("keep")} className="rounded-lg border px-2 py-1">
            Keep it here
          </button>
          {fitQuestion.other_courses.length > 0 && (
            <div className="flex items-end gap-2">
              <label className="block">
                Move it to
                <select
                  value={moveTo}
                  onChange={(e) => setMoveTo(e.target.value)}
                  className="mt-1 block rounded border border-slate-300 p-1"
                >
                  {fitQuestion.other_courses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </label>
              <button type="button" onClick={() => void answerFit("move")} className="rounded-lg border px-2 py-1">
                Move it
              </button>
            </div>
          )}
          <div className="flex items-end gap-2">
            <label className="block">
              Or a new course called
              <input
                value={newCourse}
                onChange={(e) => setNewCourse(e.target.value)}
                className="mt-1 block rounded border border-slate-300 p-1"
              />
            </label>
            <button
              type="button"
              onClick={() => void answerFit("new_course")}
              disabled={!newCourse.trim()}
              className="rounded-lg border px-2 py-1 disabled:opacity-50"
            >
              Move it to a new course
            </button>
          </div>
        </div>
      )}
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

type FitView = LectureFitView;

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
