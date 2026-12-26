import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient, Course } from "@vb/api-client";
import { Card } from "@vb/ui";
import { type FormEvent, useState } from "react";

import { describeGoal, EMPTY_GOAL, type Goal, GoalFields } from "./GoalFields";

// Your courses: create one with what you're studying and why (F27), optionally following an official exam outline
// (F18), and pick one to work on. The chosen course's goal can be changed later.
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
  const [goal, setGoal] = useState<Goal>(EMPTY_GOAL);
  const [examCode, setExamCode] = useState("CLF-C02");
  const [adding, setAdding] = useState(false); // the form is long: with courses already there, it waits for a click
  const certificate = goal.reason === "certificate";

  const create = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST("/v1/courses", {
        body: { name, platform: platform || null, exam_code: certificate ? examCode || null : null, goal },
      });
      if (error || !data) throw new Error("Could not create the course.");
      return data;
    },
    onSuccess: (course) => {
      setName("");
      setGoal(EMPTY_GOAL);
      setAdding(false);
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
              {course.goal && (
                <span className="block text-sm opacity-75">{describeGoal(course.goal, course.days_left)}</span>
              )}
            </button>
            {course.id === selectedId && <ChangeGoal api={api} course={course} />}
          </li>
        ))}
      </ul>

      {courses.data && courses.data.length > 0 && !adding && (
        <button
          type="button"
          onClick={() => setAdding(true)}
          className="w-full rounded-lg border border-dashed border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"
        >
          + New course
        </button>
      )}
      {(courses.data?.length === 0 || adding) && (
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
          <GoalFields goal={goal} onChange={setGoal} />
          {certificate && (
            <label className="block">
              Exam outline
              <select
                value={examCode}
                onChange={(e) => setExamCode(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
              >
                {exams.data?.map((exam) => (
                  <option key={exam.code} value={exam.code}>
                    {exam.code}: {exam.name}
                  </option>
                ))}
                <option value="">Not listed</option>
              </select>
            </label>
          )}
          {certificate && examCode === "" && (
            <p className="text-sm text-slate-600">
              Its exam outline isn&apos;t loaded yet, so the course works without one (questions are less certain).
            </p>
          )}
          <label className="block">
            Platform (optional)
            <input
              value={platform}
              onChange={(e) => setPlatform(e.target.value)}
              placeholder="DataCamp, YouTube, …"
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
            />
          </label>
          <button type="submit" disabled={create.isPending} className="rounded-lg bg-slate-900 px-4 py-2 text-white">
            {create.isPending ? "Creating…" : "Create course"}
          </button>
          {create.isError && <p className="text-red-700">{create.error.message}</p>}
        </form>
      )}
    </Card>
  );
}

// Change the chosen course's goal (F27). Questions already written stay as they are.
function ChangeGoal({ api, course }: { api: ApiClient; course: Course }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [goal, setGoal] = useState<Goal>(course.goal ?? { ...EMPTY_GOAL, topic: course.name });
  const save = useMutation({
    mutationFn: async () => {
      const { error } = await api.PUT("/v1/courses/{course_id}/goal", {
        params: { path: { course_id: course.id } },
        body: goal,
      });
      if (error) throw new Error("Could not save the goal.");
    },
    onSuccess: () => {
      setEditing(false);
      void queryClient.invalidateQueries({ queryKey: ["courses"] });
    },
  });

  if (!editing) {
    return (
      <button type="button" onClick={() => setEditing(true)} className="mt-1 ml-3 text-sm underline">
        Change goal
      </button>
    );
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
      className="mt-2 space-y-2 rounded-lg border border-slate-200 p-3"
    >
      <GoalFields goal={goal} onChange={setGoal} />
      <button type="submit" disabled={save.isPending} className="rounded-lg bg-slate-900 px-3 py-1 text-white">
        Save goal
      </button>
      {save.isError && <p className="text-red-700">{save.error.message}</p>}
    </form>
  );
}
