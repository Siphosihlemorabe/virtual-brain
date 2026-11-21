import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient } from "@vb/api-client";
import { Card } from "@vb/ui";
import { type FormEvent, useState } from "react";

// Your courses: create one (optionally following an official exam outline, F18) and pick one to work on.
export function CoursesPanel({
  api,
  selectedId,
  onSelect,
}: {
  api: ApiClient;
  selectedId: string | null;
  onSelect: (courseId: string) => void;
}) {
  const queryClient = useQueryClient();
  const courses = useQuery({
    queryKey: ["courses"],
    queryFn: async () => (await api.GET("/v1/courses")).data ?? [],
  });
  const exams = useQuery({
    queryKey: ["exams"],
    queryFn: async () => (await api.GET("/v1/exams")).data ?? [],
  });

  const [name, setName] = useState("");
  const [platform, setPlatform] = useState("");
  const [examCode, setExamCode] = useState("CLF-C02");

  const create = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST("/v1/courses", {
        body: { name, platform: platform || null, exam_code: examCode || null },
      });
      if (error || !data) throw new Error("Could not create the course.");
      return data;
    },
    onSuccess: (course) => {
      setName("");
      void queryClient.invalidateQueries({ queryKey: ["courses"] }); // reload the list
      onSelect(course.id);
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    create.mutate();
  }

  return (
    <Card title="Your courses">
      {courses.data?.length === 0 && <p className="mb-3">No courses yet. Create your first one below.</p>}
      <ul className="mb-4 space-y-1">
        {courses.data?.map((course) => (
          <li key={course.id}>
            <button
              type="button"
              onClick={() => onSelect(course.id)}
              className={`w-full rounded-lg px-3 py-2 text-left ${course.id === selectedId ? "bg-slate-900 text-white" : "hover:bg-slate-100"}`}
            >
              {course.name}
              <span className="ml-2 text-sm opacity-75">
                {course.exam_code ? `follows ${course.exam_code}` : "no exam outline: less certain"}
              </span>
            </button>
          </li>
        ))}
      </ul>

      <form onSubmit={submit} className="space-y-2 border-t border-slate-200 pt-4">
        <h3 className="font-medium text-slate-900">New course</h3>
        <label className="block">
          Name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
          />
        </label>
        <label className="block">
          Platform (optional)
          <input
            value={platform}
            onChange={(e) => setPlatform(e.target.value)}
            placeholder="DataCamp, YouTube, …"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
          />
        </label>
        <label className="block">
          Exam outline
          <select
            value={examCode}
            onChange={(e) => setExamCode(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
          >
            <option value="">None (any course)</option>
            {exams.data?.map((exam) => (
              <option key={exam.code} value={exam.code}>
                {exam.code}: {exam.name}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" disabled={create.isPending} className="rounded-lg bg-slate-900 px-4 py-2 text-white">
          {create.isPending ? "Creating…" : "Create course"}
        </button>
        {create.isError && <p className="text-red-700">{create.error.message}</p>}
      </form>
    </Card>
  );
}
