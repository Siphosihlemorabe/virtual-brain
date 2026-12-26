import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ApiClient, Lecture, Note } from "@vb/api-client";
import { Card } from "@vb/ui";
import { type FormEvent, useState } from "react";

import { clock } from "../courses/LecturesPanel";
import { QuizPanel } from "../quiz/QuizPanel";

// Your own notes on the course (F29): on the chosen lecture (optionally at a moment) or on the whole course, kept
// until you delete them. Research §12.4: notes help most when tested on, so they also feed questions (F29b).
export function NotesPanel({
  api,
  courseId,
  selectedLectureId,
}: {
  api: ApiClient;
  courseId: string;
  selectedLectureId: string | null;
}) {
  const queryClient = useQueryClient();
  const notes = useQuery({
    queryKey: ["notes", courseId],
    queryFn: async () =>
      (await api.GET("/v1/courses/{course_id}/notes", { params: { path: { course_id: courseId } } })).data ?? [],
  });
  const lectures = useQuery({
    queryKey: ["lectures", courseId],
    queryFn: async () =>
      (await api.GET("/v1/courses/{course_id}/lectures", { params: { path: { course_id: courseId } } })).data ?? [],
  });
  const refresh = () => void queryClient.invalidateQueries({ queryKey: ["notes", courseId] });

  const [text, setText] = useState("");
  const [at, setAt] = useState("");
  const add = useMutation({
    mutationFn: async () => {
      const { error } = await api.POST("/v1/courses/{course_id}/notes", {
        params: { path: { course_id: courseId } },
        body: { text, lecture_id: selectedLectureId, at_s: selectedLectureId ? seconds(at) : null },
      });
      if (error) throw new Error("Could not save the note.");
    },
    onSuccess: () => {
      setText("");
      setAt("");
      refresh();
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    add.mutate();
  }

  const lectureTitle = (id: string) => lectures.data?.find((l: Lecture) => l.id === id)?.title ?? "A lecture";
  const where = selectedLectureId ? `on ${lectureTitle(selectedLectureId)}` : "on the whole course";

  return (
    <Card title="Notes">
      <form onSubmit={submit} className="mb-4 space-y-2">
        <label className="block">
          New note
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={3}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
          />
        </label>
        {selectedLectureId && (
          <label className="block">
            At (m:ss, optional)
            <input
              value={at}
              onChange={(e) => setAt(e.target.value)}
              placeholder="1:05"
              className="mt-1 block w-24 rounded-lg border border-slate-300 px-3 py-2"
            />
          </label>
        )}
        <button
          type="submit"
          disabled={!text.trim() || add.isPending}
          className="rounded-lg bg-slate-900 px-3 py-1 text-white disabled:opacity-50"
        >
          Save note
        </button>
        <span className="ml-2 text-sm text-slate-600">{where}</span>
        {add.isError && <p className="text-red-700">{add.error.message}</p>}
      </form>

      {notes.data?.length === 0 && <p className="text-sm">No notes yet.</p>}
      <ul className="space-y-3">
        {notes.data?.map((note) => (
          <NoteItem
            key={note.id}
            api={api}
            note={note}
            about={note.lecture_id ? about(lectureTitle(note.lecture_id), note.at_s) : "Whole course"}
            onChanged={refresh}
          />
        ))}
      </ul>
    </Card>
  );
}

function NoteItem({
  api,
  note,
  about,
  onChanged,
}: {
  api: ApiClient;
  note: Note;
  about: string;
  onChanged: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [quizzing, setQuizzing] = useState(false); // F29: "Quiz me on this note" was pressed
  const questions = useQuery({
    queryKey: ["note-questions", note.id],
    enabled: quizzing,
    queryFn: async () =>
      (await api.GET("/v1/notes/{note_id}/questions", { params: { path: { note_id: note.id } } })).data ?? null,
    refetchInterval: (query) =>
      query.state.data?.status === "queued" || query.state.data?.status === "running" ? 2000 : false,
  });
  const ask = useMutation({
    mutationFn: async () => {
      await api.POST("/v1/notes/{note_id}/questions", { params: { path: { note_id: note.id } } });
    },
    onSuccess: () => setQuizzing(true),
  });
  const status = questions.data?.status;
  const [draft, setDraft] = useState(note.text);
  const save = useMutation({
    mutationFn: async () => {
      await api.PUT("/v1/notes/{note_id}", { params: { path: { note_id: note.id } }, body: { text: draft } });
    },
    onSuccess: () => {
      setEditing(false);
      onChanged();
    },
  });
  const remove = useMutation({
    mutationFn: async () => {
      await api.DELETE("/v1/notes/{note_id}", { params: { path: { note_id: note.id } } });
    },
    onSuccess: onChanged,
  });

  return (
    <li className="rounded-lg bg-slate-50 p-3 text-sm">
      <p className="text-slate-600">{about}</p>
      {editing ? (
        <div className="space-y-1">
          <label className="block">
            Edit note
            <textarea
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              rows={3}
              className="mt-1 w-full rounded-lg border border-slate-300 px-2 py-1"
            />
          </label>
          <button type="button" onClick={() => save.mutate()} className="rounded-lg bg-slate-900 px-2 py-1 text-white">
            Save
          </button>
        </div>
      ) : (
        <p className="whitespace-pre-wrap">{note.text}</p>
      )}
      <div className="mt-1 flex gap-2">
        {!editing && (
          <button type="button" onClick={() => setEditing(true)} className="underline">
            Edit
          </button>
        )}
        {!quizzing && (
          <button type="button" onClick={() => ask.mutate()} disabled={ask.isPending} className="underline">
            Quiz me on this note
          </button>
        )}
        {confirming ? (
          <>
            <button type="button" onClick={() => remove.mutate()} className="rounded bg-red-700 px-2 text-white">
              Yes, delete it
            </button>
            <button type="button" onClick={() => setConfirming(false)} className="underline">
              Cancel
            </button>
          </>
        ) : (
          <button type="button" onClick={() => setConfirming(true)} className="underline">
            Delete
          </button>
        )}
      </div>
      {quizzing && (status === "queued" || status === "running") && (
        <p className="mt-2 text-slate-600">Writing questions from your note…</p>
      )}
      {quizzing && status === "failed" && (
        <p className="mt-2 text-red-700">Couldn't write questions ({questions.data?.error ?? "unknown error"}).</p>
      )}
      {quizzing && status === "done" && questions.data?.live === 0 && (
        <p className="mt-2 text-slate-600">
          No questions could be made: the note needs to mention something this course teaches.
        </p>
      )}
      {quizzing && status === "done" && (questions.data?.live ?? 0) > 0 && (
        <div className="mt-2">
          <QuizPanel api={api} noteId={note.id} />
        </div>
      )}
    </li>
  );
}

function about(title: string, atS: number | null): string {
  return atS === null ? title : `${title} · ${clock(atS)}`;
}

/** "1:05" → 65; "" or anything unreadable → null (the note is then on the lecture as a whole). */
function seconds(text: string): number | null {
  const match = /^(\d+):([0-5]\d)$/.exec(text.trim());
  return match ? Number(match[1]) * 60 + Number(match[2]) : null;
}
