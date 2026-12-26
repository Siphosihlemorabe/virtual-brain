import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient, Capture, SegmentProgress } from "@vb/api-client";
import { Card } from "@vb/ui";
import { useEffect } from "react";

// How the agents are getting on with each segment of a lecture (F4-F6): preparing, ready, or failed with a
// "Try again" button, plus the agents' log. Counts only: the questions stay hidden until the quiz (M3).
// Captured parts that aren't a segment yet are listed too (F26): transcribing, no speech, or failed.
export function ProgressPanel({ api, lectureId }: { api: ApiClient; lectureId: string }) {
  const queryClient = useQueryClient();
  const progress = useQuery({
    queryKey: ["progress", lectureId],
    queryFn: async () =>
      (await api.GET("/v1/lectures/{lecture_id}/progress", { params: { path: { lecture_id: lectureId } } })).data ?? [],
    refetchInterval: (query) => pollEvery(query.state.data),
  });
  const captures = useQuery({
    queryKey: ["captures", lectureId],
    queryFn: async () =>
      (await api.GET("/v1/lectures/{lecture_id}/captures", { params: { path: { lecture_id: lectureId } } })).data ?? [],
    refetchInterval: (query) =>
      query.state.data?.some((c) => c.status === "queued" || c.status === "running") ? 2000 : false,
  });
  const notYetSegments = captures.data?.filter((c) => c.segment_id === null) ?? [];
  const retry = useMutation({
    mutationFn: async (segmentId: string) =>
      api.POST("/v1/segments/{segment_id}/retry", { params: { path: { segment_id: segmentId } } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["progress", lectureId] }),
  });

  // When another segment finishes, its concepts are new: refresh the concepts list too.
  const finished = progress.data?.filter((s) => s.status === "done").length ?? 0;
  useEffect(() => {
    void queryClient.invalidateQueries({ queryKey: ["concepts", lectureId] });
  }, [finished, lectureId, queryClient]);

  return (
    <Card title="Questions">
      <ul className="space-y-3">
        {notYetSegments.map((part) => (
          <li key={part.id} className="rounded-lg bg-slate-50 p-3 text-sm">
            {describePart(part)}
          </li>
        ))}
        {progress.data?.map((segment) => (
          <li key={segment.segment_id} className="rounded-lg bg-slate-50 p-3">
            <p className="text-sm">
              <span className="font-semibold text-slate-900">Segment {segment.position + 1}: </span>
              {describe(segment)}
            </p>
            {segment.status === "failed" && (
              <button
                type="button"
                onClick={() => retry.mutate(segment.segment_id)}
                disabled={retry.isPending}
                className="mt-2 rounded-lg bg-slate-900 px-3 py-1 text-sm text-white disabled:opacity-50"
              >
                Try again
              </button>
            )}
            {segment.log.length > 0 && (
              <details className="mt-2">
                <summary className="cursor-pointer text-sm text-slate-600">
                  Agent log ({segment.log.length} lines)
                </summary>
                <ul className="mt-1 space-y-0.5 font-mono text-xs">
                  {segment.log.map((line, i) => (
                    <li key={i} data-kind={line.kind} className={KIND_STYLE[line.kind] ?? ""}>
                      <span className="mr-2 opacity-60">{line.agent}</span>
                      <span>{line.message}</span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </li>
        ))}
      </ul>
    </Card>
  );
}

// The Reviewer's self-correction stands out: flag (amber), fix (blue), re-check (green), error (red).
const KIND_STYLE: Record<string, string> = {
  flag: "text-amber-700",
  fix: "text-blue-700",
  recheck: "text-green-700",
  error: "text-red-700",
};

function describePart(part: Capture): string {
  const at = `Part from ${clock(part.start_s)}`;
  if (part.status === "failed") return `${at}: couldn't be transcribed (${part.error ?? "unknown error"}).`;
  if (part.status === "done") return `${at}: no speech was heard, so no questions.`;
  return `${at}: transcribing…`;
}

function clock(seconds: number): string {
  const s = Math.floor(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function describe(segment: SegmentProgress): string {
  switch (segment.status) {
    case "queued":
    case "running":
      return "Preparing questions…";
    case "failed":
      return `Couldn't prepare questions (${segment.error ?? "unknown error"}).`;
    case "not queued":
      return "Not prepared: imported before questions were made automatically.";
    case "done": {
      if (segment.live === 0 && segment.dropped === 0) return "No questions: nothing new is taught here.";
      const ready = `${segment.live} question${segment.live === 1 ? "" : "s"} ready`;
      return segment.dropped ? `${ready} · ${segment.dropped} dropped by the Reviewer` : ready;
    }
  }
}

// Check again every 2 seconds, but only while some segment is still waiting or being worked on.
export function pollEvery(progress: SegmentProgress[] | undefined): number | false {
  return progress?.some((s) => s.status === "queued" || s.status === "running") ? 2000 : false;
}
