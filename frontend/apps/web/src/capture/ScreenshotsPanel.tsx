import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient, Screenshot } from "@vb/api-client";
import { Card } from "@vb/ui";
import { useState } from "react";

import { screenshotUrl } from "../api";
import { clock } from "../courses/LecturesPanel";

// A lecture's screenshots (F21): kept until you delete them, so here you can see them and delete any of them.
export function ScreenshotsPanel({ api, lectureId }: { api: ApiClient; lectureId: string }) {
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState<string | null>(null); // the one waiting for "Yes, delete it"
  const shots = useQuery({
    queryKey: ["screenshots", lectureId],
    queryFn: async () =>
      (await api.GET("/v1/lectures/{lecture_id}/screenshots", { params: { path: { lecture_id: lectureId } } })).data ??
      [],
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
      <ul className="grid grid-cols-2 gap-3">
        {shots.data?.map((shot) => (
          <li key={shot.id} className="space-y-1">
            <img
              src={screenshotUrl(shot.id)}
              alt={`Screenshot at ${clock(shot.at_s)}`}
              className="w-full rounded-lg border border-slate-200"
            />
            <p className="text-sm text-slate-600">{caption(shot)}</p>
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
    </Card>
  );
}

function caption(shot: Screenshot): string {
  return shot.trigger === "manual" ? `${clock(shot.at_s)} · added by you` : clock(shot.at_s);
}
