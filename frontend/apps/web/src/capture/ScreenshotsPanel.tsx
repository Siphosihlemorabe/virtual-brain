import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient, Screenshot, ScreenLabelQuality } from "@vb/api-client";
import { Card } from "@vb/ui";
import { useState } from "react";

import { screenshotUrl } from "../api";
import { clock } from "../courses/LecturesPanel";

// A lecture's screenshots (F21): kept until you delete them, so here you can see them and delete any of them.
// Each also shows what the screen reader saw, and you can say what it really is: those labels measure the reader
// before course-quiz answers are switched on (F25, research §11.3).
export function ScreenshotsPanel({ api, lectureId }: { api: ApiClient; lectureId: string }) {
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState<string | null>(null); // the one waiting for "Yes, delete it"
  const shots = useQuery({
    queryKey: ["screenshots", lectureId],
    queryFn: async () =>
      (await api.GET("/v1/lectures/{lecture_id}/screenshots", { params: { path: { lecture_id: lectureId } } })).data ??
      [],
  });
  const quality = useQuery({
    queryKey: ["screen-labels"],
    queryFn: async () => (await api.GET("/v1/quality/screen-labels")).data ?? null,
  });
  const label = useMutation({
    mutationFn: async ({ id, kind }: { id: string; kind: Kind }) => {
      await api.PUT("/v1/screenshots/{screenshot_id}/hand-label", {
        params: { path: { screenshot_id: id } },
        body: { kind },
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["screenshots", lectureId] });
      void queryClient.invalidateQueries({ queryKey: ["screen-labels"] });
    },
  });
  const remove = useMutation({
    mutationFn: async (id: string) => {
      const { error } = await api.DELETE("/v1/screenshots/{screenshot_id}", {
        params: { path: { screenshot_id: id } },
      });
      if (error) throw new Error("The screenshot could not be deleted.");
    },
    onSuccess: () => {
      setConfirming(null);
      void queryClient.invalidateQueries({ queryKey: ["screenshots", lectureId] });
    },
  });

  return (
    <Card title="Screenshots">
      {shots.data?.length === 0 && <p>No screenshots kept for this lecture.</p>}
      <ul className="grid grid-cols-2 gap-3 lg:grid-cols-3">
        {shots.data?.map((shot) => (
          <li key={shot.id} className="space-y-1">
            <img
              src={screenshotUrl(shot.id)}
              alt={`Screenshot at ${clock(shot.at_s)}`}
              className="w-full rounded-lg border border-slate-200"
            />
            <p className="text-sm text-slate-600">{caption(shot)}</p>
            <p className="text-sm">{shot.kind ? `Seen as: ${KIND_NAMES[shot.kind as Kind]}` : "Not read yet"}</p>
            <label className="block text-sm">
              Really is
              <select
                value={shot.hand_kind ?? ""}
                onChange={(e) => label.mutate({ id: shot.id, kind: e.target.value as Kind })}
                className="ml-2 rounded border border-slate-300 p-1"
              >
                <option value="" disabled>
                  choose…
                </option>
                {(Object.keys(KIND_NAMES) as Kind[]).map((kind) => (
                  <option key={kind} value={kind}>
                    {KIND_NAMES[kind]}
                  </option>
                ))}
              </select>
            </label>
            {confirming === shot.id ? (
              <div className="flex gap-2 text-sm">
                <button
                  type="button"
                  onClick={() => remove.mutate(shot.id)}
                  disabled={remove.isPending}
                  className="rounded-lg bg-red-700 px-2 py-1 text-white"
                >
                  Yes, delete it
                </button>
                <button type="button" onClick={() => setConfirming(null)} className="rounded-lg border px-2 py-1">
                  Cancel
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setConfirming(shot.id)}
                className="rounded-lg border border-slate-300 px-2 py-1 text-sm"
              >
                Delete
              </button>
            )}
          </li>
        ))}
      </ul>
      {remove.isError && <p className="mt-2 text-red-700">{remove.error.message}</p>}
      {quality.data && quality.data.compared > 0 && <p className="mt-3 text-sm">{agreement(quality.data)}</p>}
    </Card>
  );
}

type Kind = "video" | "quiz" | "coding_exercise" | "other";
const KIND_NAMES: Record<Kind, string> = {
  video: "video",
  quiz: "quiz",
  coding_exercise: "coding exercise",
  other: "other",
};
const MIN_HAND_LABELS = 50; // spec F25: measured on at least 50 screenshots

function agreement(q: ScreenLabelQuality): string {
  const share = Math.round((q.accuracy ?? 0) * 100);
  const quizzes = `${q.quizzes_found} quizzes found, ${q.quizzes_missed} missed, ${q.false_quizzes} false`;
  const left = MIN_HAND_LABELS - q.compared;
  const status = q.measured ? "Enough to decide on course-quiz answers." : `Label ${left} more to finish measuring.`;
  return `The screen reader agreed with your labels on ${q.agreed} of ${q.compared} (${share}%): ${quizzes}. ${status}`;
}

function caption(shot: Screenshot): string {
  return shot.trigger === "manual" ? `${clock(shot.at_s)} · added by you` : clock(shot.at_s);
}
