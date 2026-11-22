import { useQuery } from "@tanstack/react-query";
import type { ApiClient, BrainSummary } from "@vb/api-client";
import { Card } from "@vb/ui";
import { lazy, Suspense } from "react";

// Loaded only when there is something to draw: three.js is large, and the list works without it.
const Brain3D = lazy(() => import("./Brain3D"));

// The Brain page's plain list (F13): two honest numbers and what to do next. It does the work; the 3D view (F14)
// only makes the same numbers visible.
export function BrainPanel({ api, courseId }: { api: ApiClient; courseId: string }) {
  const brain = useQuery({
    queryKey: ["brain", courseId],
    queryFn: async () =>
      (await api.GET("/v1/courses/{course_id}/brain", { params: { path: { course_id: courseId } } })).data!,
    refetchInterval: 10_000, // answers and reviews change it; a light refresh keeps it current
  });
  const b = brain.data;
  if (!b) return null;

  return (
    <Card title="Your Brain">
      <p className="mb-2 text-sm text-slate-600">
        {b.course}
        {b.current_lecture && ` · ${b.current_lecture}`}
      </p>
      {b.learned === null ? (
        <p className="mb-2">Answer a few questions and the Brain will start to show what you know.</p>
      ) : (
        <p className="mb-2 flex gap-4 text-lg font-semibold text-slate-900">
          <span>Learned {percent(b.learned)}</span>
          <span>Would recall today {percent(b.recall_today ?? 0)}</span>
        </p>
      )}
      <ul className="space-y-1 text-sm">
        <li>{listed("Due now", b.due_now)}</li>
        {b.overconfident.length > 0 && <li>{listed("Overconfident", b.overconfident)}</li>}
        {b.often_confused.length > 0 && (
          <li>Often confused: {b.often_confused.map((p) => `${p.concept} ↔ ${p.confused_with}`).join(", ")}</li>
        )}
        {b.ready_next.length > 0 && <li>Ready to learn next: {b.ready_next.map((c) => c.name).join(", ")}</li>}
      </ul>
      {b.concepts.length > 0 && (
        <Suspense fallback={<p className="mt-3 text-sm text-slate-500">Loading the 3D view…</p>}>
          <div className="mt-3">
            <Brain3D summary={b} />
          </div>
        </Suspense>
      )}
    </Card>
  );
}

function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function listed(label: string, concepts: BrainSummary["due_now"]): string {
  if (concepts.length === 0) return `${label}: nothing`;
  return `${label} (${concepts.length}): ${concepts.map((c) => c.name).join(", ")}`;
}
