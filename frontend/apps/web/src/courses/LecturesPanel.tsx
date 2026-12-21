import { useQuery } from "@tanstack/react-query";
import type { ApiClient } from "@vb/api-client";
import { Card } from "@vb/ui";

import { FitLabel, FitQuality } from "./FitLabel";

// A course's lectures, and the segments of the selected one, with their timestamps. Captured lectures also show what
// the fit judge thought, with your own label to measure it (F28).
export function LecturesPanel({
  api,
  courseId,
  selectedLectureId,
  onSelect,
}: {
  api: ApiClient;
  courseId: string;
  selectedLectureId: string | null;
  onSelect: (lectureId: string) => void;
}) {
  const lectures = useQuery({
    queryKey: ["lectures", courseId],
    queryFn: async () =>
      (await api.GET("/v1/courses/{course_id}/lectures", { params: { path: { course_id: courseId } } })).data ?? [],
  });
  const segments = useQuery({
    queryKey: ["segments", selectedLectureId],
    enabled: selectedLectureId !== null, // only fetch once a lecture is chosen
    queryFn: async () =>
      (await api.GET("/v1/lectures/{lecture_id}/segments", { params: { path: { lecture_id: selectedLectureId! } } }))
        .data ?? [],
  });

  return (
    <Card title="Lectures">
      {lectures.data?.length === 0 && <p>No lectures yet. Import a transcript above.</p>}
      <ul className="mb-4 space-y-1">
        {lectures.data?.map((lecture) => (
          <li key={lecture.id}>
            <button
              type="button"
              onClick={() => onSelect(lecture.id)}
              className={`w-full rounded-lg px-3 py-2 text-left ${lecture.id === selectedLectureId ? "bg-slate-900 text-white" : "hover:bg-slate-100"}`}
            >
              {lecture.title}
              <span className="ml-2 text-sm opacity-75">
                {lecture.segment_count} segment{lecture.segment_count === 1 ? "" : "s"} · {lecture.source}
              </span>
            </button>
            {lecture.source === "capture" && <FitLabel api={api} lecture={lecture} />}
          </li>
        ))}
      </ul>
      <FitQuality api={api} />

      {/* Folded away: the quiz below is what you came for; the transcript is there when you want to check it. */}
      {segments.data && segments.data.length > 0 && (
        <details className="rounded-lg border border-slate-200 p-3">
          <summary className="cursor-pointer text-sm font-medium text-slate-900">
            Transcript ({segments.data.length} segment{segments.data.length === 1 ? "" : "s"})
          </summary>
          {segments.data.map((segment) => (
            <section key={segment.id} className="mt-3 rounded-lg bg-slate-50 p-3">
              <h3 className="mb-1 text-sm font-semibold text-slate-900">
                Segment {segment.position + 1}
                {segment.start_s !== null && ` · ${clock(segment.start_s)}–${clock(segment.end_s ?? segment.start_s)}`}
              </h3>
              <p className="text-sm leading-relaxed">{segment.lines.map((line) => line.text).join(" ")}</p>
            </section>
          ))}
        </details>
      )}
    </Card>
  );
}

export function clock(seconds: number): string {
  const s = Math.floor(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}
