import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient } from "@vb/api-client";
import { Card } from "@vb/ui";
import { useState } from "react";

import { QuizPanel } from "./QuizPanel";

// Spot the error (F19): a separate, clearly labelled round. Each statement is a lecture quote with one fact changed;
// you say how sure you are, then what it should say. Made on request, from concepts you've already answered right
// (research §13: planted errors help once you know the topic, and the benefit shows a week later).
export function SpotTheError({ api, courseId }: { api: ApiClient; courseId: string }) {
  const queryClient = useQueryClient();
  const [asked, setAsked] = useState(false);
  const round = useQuery({
    queryKey: ["spot", courseId],
    queryFn: async () =>
      (await api.GET("/v1/courses/{course_id}/spot-the-error", { params: { path: { course_id: courseId } } })).data!,
    refetchInterval: (query) => (query.state.data?.preparing ? 3000 : false), // until the job is done
  });
  const make = useMutation({
    mutationFn: async () =>
      (await api.POST("/v1/courses/{course_id}/spot-the-error", { params: { path: { course_id: courseId } } })).data!,
    onSuccess: (data) => {
      setAsked(true);
      queryClient.setQueryData(["spot", courseId], data);
    },
  });

  const data = round.data;
  if (!data) return null;
  if (data.questions.length > 0) {
    // The round's statements, answered like the quiz; a new set of statements starts a new quiz.
    return <QuizPanel key={data.questions.map((q) => q.item_id).join()} api={api} spotCourseId={courseId} />;
  }
  return (
    <Card title="Spot the error">
      <p className="mb-3 text-sm">
        A short round of statements from your lectures in which one fact is wrong. Catching and fixing it helps you
        remember, a week from now more than today. It uses only what you&apos;ve already answered right.
      </p>
      {data.preparing ? (
        <p className="text-sm text-slate-600">Preparing a round… (this takes a minute)</p>
      ) : (
        <>
          {asked && (
            <p className="mb-2 text-sm text-amber-800">
              No round this time: it needs concepts you&apos;ve answered right. Answer a few more questions first.
            </p>
          )}
          <button
            type="button"
            disabled={make.isPending}
            onClick={() => make.mutate()}
            className="rounded-lg bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-50"
          >
            Make a round
          </button>
        </>
      )}
    </Card>
  );
}
