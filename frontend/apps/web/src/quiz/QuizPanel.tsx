import { useMutation, useQuery } from "@tanstack/react-query";
import type { AnswerResult, ApiClient } from "@vb/api-client";
import { Card } from "@vb/ui";
import { useState } from "react";

import { screenshotUrl } from "../api";
import { clock } from "../courses/LecturesPanel";
import { Explanation } from "./Explanation";
import { ReportBox } from "./ReportBox";

type Confidence = "guessing" | "fairly_sure" | "sure";

// D5: three levels, asked BEFORE the options appear, so the answer can't change how sure you say you were.
const CONFIDENCE: { value: Confidence; label: string }[] = [
  { value: "guessing", label: "Guessing" },
  { value: "fairly_sure", label: "Fairly sure" },
  { value: "sure", label: "Sure" },
];

// A lecture's quiz (F7), or a course's due reviews (F12): how sure are you → the options → feedback with the
// quote → next question. Give `lectureId` for the quiz, `reviewCourseId` for reviews, `noteId` for a note's
// quiz (F29), or `spotCourseId` for a "Spot the error" round (F19).
export function QuizPanel({
  api,
  lectureId,
  reviewCourseId,
  noteId,
  practice,
  spotCourseId,
  now = () => performance.now(), // the clock for seconds_taken; tests pass their own
}: {
  api: ApiClient;
  lectureId?: string;
  reviewCourseId?: string;
  noteId?: string;
  practice?: { courseId: string; domain?: string; concept?: string }; // a library section (F29)
  spotCourseId?: string;
  now?: () => number;
}) {
  const reviewing = reviewCourseId !== undefined;
  const quiz = useQuery({
    queryKey: spotCourseId
      ? ["spot-quiz", spotCourseId]
      : reviewing
        ? ["reviews", reviewCourseId]
        : noteId
          ? ["note-quiz", noteId]
          : practice
            ? ["practice", practice]
            : ["quiz", lectureId],
    queryFn: async () =>
      spotCourseId
        ? ((
            await api.GET("/v1/courses/{course_id}/spot-the-error", {
              params: { path: { course_id: spotCourseId } },
            })
          ).data?.questions ?? [])
        : practice
          ? ((
              await api.GET("/v1/courses/{course_id}/practice", {
                params: {
                  path: { course_id: practice.courseId },
                  query: { domain: practice.domain, concept: practice.concept },
                },
              })
            ).data ?? [])
          : noteId
            ? ((await api.GET("/v1/notes/{note_id}/quiz", { params: { path: { note_id: noteId } } })).data ?? [])
            : reviewing
              ? ((await api.GET("/v1/courses/{course_id}/reviews", { params: { path: { course_id: reviewCourseId } } }))
                  .data ?? [])
              : ((await api.GET("/v1/lectures/{lecture_id}/quiz", { params: { path: { lecture_id: lectureId! } } }))
                  .data ?? []),
    staleTime: Infinity, // keep the shuffled order while answering; a new session shuffles again
  });
  const name = spotCourseId ? "Spot the error" : reviewing ? "Review" : "Quiz";
  const [position, setPosition] = useState(0);
  const [confidence, setConfidence] = useState<Confidence | null>(null);
  const [shownAt, setShownAt] = useState(0); // when the options appeared, for seconds_taken
  const [feedback, setFeedback] = useState<AnswerResult | null>(null);
  const [right, setRight] = useState(0);
  const [reported, setReported] = useState(false); // "This is wrong" was sent for the current question
  const [chosenIndex, setChosenIndex] = useState<number | null>(null); // the option picked, for F31

  const submit = useMutation({
    mutationFn: async ({ itemId, chosen }: { itemId: string; chosen: number }) => {
      setChosenIndex(chosen);
      const seconds = Math.max(0, (now() - shownAt) / 1000);
      const { data } = await api.POST("/v1/items/{item_id}/attempts", {
        params: { path: { item_id: itemId } },
        body: { confidence: confidence!, chosen_index: chosen, seconds_taken: Math.round(seconds * 10) / 10 },
      });
      return data!;
    },
    onSuccess: (result) => {
      setFeedback(result);
      if (result.correct) setRight((n) => n + 1);
    },
  });

  const questions = quiz.data ?? [];
  const question = questions[position];

  function chooseConfidence(value: Confidence) {
    setConfidence(value);
    setShownAt(now());
  }

  function next() {
    setPosition((p) => p + 1);
    setConfidence(null);
    setFeedback(null);
    setReported(false);
  }

  if (quiz.isSuccess && questions.length === 0) {
    return (
      <Card title={name}>
        <p>
          {reviewing
            ? "Nothing to review right now. Come back later: reviews are spaced out."
            : "No questions ready yet."}
        </p>
      </Card>
    );
  }
  if (quiz.isSuccess && !question) {
    return (
      <Card title={name}>
        <p>
          Done: {right} of {questions.length} right.
        </p>
      </Card>
    );
  }
  if (!question) return null;

  return (
    <Card title={`${name} · question ${position + 1} of ${questions.length}`}>
      <p className="mb-3 font-semibold text-slate-900">{question.question}</p>

      {confidence === null && !reported && (
        <div>
          <p className="mb-2 text-sm text-slate-600">How sure are you?</p>
          <div className="flex gap-2">
            {CONFIDENCE.map((c) => (
              <button
                key={c.value}
                type="button"
                onClick={() => chooseConfidence(c.value)}
                className="rounded-lg border border-slate-300 px-3 py-1 hover:bg-slate-100"
              >
                {c.label}
              </button>
            ))}
          </div>
        </div>
      )}

      {confidence !== null && feedback === null && !reported && (
        <ul className="space-y-2">
          {question.options.map((option) => (
            <li key={option.index}>
              <button
                type="button"
                disabled={submit.isPending}
                onClick={() => submit.mutate({ itemId: question.item_id, chosen: option.index })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-left hover:bg-slate-100 disabled:opacity-50"
              >
                {option.text}
              </button>
            </li>
          ))}
        </ul>
      )}

      {feedback !== null && (
        <div className="space-y-2">
          {feedback.confident_error ? (
            // Hypercorrection (research §2): errors made while sure are the ones most likely to be fixed by feedback.
            <p role="alert" className="rounded-lg bg-amber-100 p-3 font-semibold text-amber-900">
              You were sure, but the answer is {feedback.key_text}. Confident mistakes like this are the ones you are
              most likely to fix: read the quote below.
            </p>
          ) : (
            <p className="font-semibold">
              {feedback.correct ? "Right." : `Not quite. The answer is ${feedback.key_text}.`}
            </p>
          )}
          {!feedback.correct && (
            // F31: why the choice was wrong, from the quote, checked by the Reviewer.
            <Explanation api={api} itemId={question.item_id} chosen={chosenIndex ?? 0} />
          )}
          {feedback.planted && (
            // F19: always say what was changed, caught or not.
            <p>
              It said “{feedback.planted.wrong}”; the lecture says “{feedback.planted.right}”.
            </p>
          )}
          {feedback.screenshot_id ? (
            // F21: the question rests on what the lecture showed, so the screenshot itself is the evidence.
            <figure className="space-y-1">
              <img
                src={screenshotUrl(feedback.screenshot_id)}
                alt="The screenshot this question rests on"
                className="w-full rounded-lg border border-slate-200"
              />
              <figcaption className="text-sm text-slate-600">
                Text on the screenshot: “{feedback.cited_quote}”
              </figcaption>
            </figure>
          ) : (
            <blockquote className="border-l-4 border-slate-300 pl-3 text-sm italic">
              {feedback.note_id && <span className="font-medium not-italic">From your note: </span>}“
              {feedback.cited_quote}”
            </blockquote>
          )}
          {feedback.cited_start_s !== null && (
            <p className="text-sm text-slate-600">
              Rewatch {clock(feedback.cited_start_s)}–{clock(feedback.cited_end_s ?? feedback.cited_start_s)}
            </p>
          )}
          <button type="button" onClick={next} className="rounded-lg bg-slate-900 px-3 py-1 text-white">
            Next question
          </button>
        </div>
      )}

      {reported && feedback === null && (
        <button type="button" onClick={next} className="mt-2 rounded-lg bg-slate-900 px-3 py-1 text-white">
          Next question
        </button>
      )}
      <div className="mt-3">
        <ReportBox key={question.item_id} api={api} itemId={question.item_id} onReported={() => setReported(true)} />
      </div>
    </Card>
  );
}
