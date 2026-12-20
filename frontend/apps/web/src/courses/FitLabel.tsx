import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient, Lecture } from "@vb/api-client";

const MIN_FIT_LABELS = 20; // spec F28: the judge is measured on at least 20 hand-labelled lectures

// What the fit judge thought of a captured lecture, and your own label to measure it (F28, research §12.3).
export function FitLabel({ api, lecture }: { api: ApiClient; lecture: Lecture }) {
  const queryClient = useQueryClient();
  const label = useMutation({
    mutationFn: async (really: "fits" | "different") => {
      await api.PUT("/v1/lectures/{lecture_id}/fit-label", {
        params: { path: { lecture_id: lecture.id } },
        body: { really },
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["lectures", lecture.course_id] });
      void queryClient.invalidateQueries({ queryKey: ["course-fit"] });
    },
  });
  const said = judged(lecture);
  return (
    <div className="mt-1 ml-3 space-y-1 text-sm">
      {said && <p>{said}</p>}
      <label className="block">
        Belongs here?
        <select
          value={lecture.fit?.really ?? ""}
          onChange={(e) => label.mutate(e.target.value as "fits" | "different")}
          className="ml-2 rounded border border-slate-300 p-1"
        >
          <option value="" disabled>
            choose…
          </option>
          <option value="fits">Yes</option>
          <option value="different">No, it's a different subject</option>
        </select>
      </label>
    </div>
  );
}

// How the judge compares with your labels, in one line; nothing until something can be compared.
export function FitQuality({ api }: { api: ApiClient }) {
  const quality = useQuery({
    queryKey: ["course-fit"],
    queryFn: async () => (await api.GET("/v1/quality/course-fit")).data ?? null,
  });
  const q = quality.data;
  if (!q || q.compared === 0) return null;
  const alarms = `${q.false_alarms} false alarm${q.false_alarms === 1 ? "" : "s"}`;
  const status = q.measured
    ? "Enough to decide whether to ask."
    : `Label ${MIN_FIT_LABELS - q.compared} more to finish measuring.`;
  return (
    <p className="mt-3 text-sm">
      The fit judge agreed with you on {q.agreed} of {q.compared} lectures: {alarms}, {q.missed} missed. {status}
    </p>
  );
}

function judged(lecture: Lecture): string | null {
  switch (lecture.fit?.status) {
    case "asked":
      return `May not fit this course: ${lecture.fit.reason ?? ""}`;
    case "fits":
      return "Fits this course.";
    case "kept":
      return "Kept in this course (your choice).";
    case "moved":
      return "Moved here (your choice).";
    default:
      return null;
  }
}
