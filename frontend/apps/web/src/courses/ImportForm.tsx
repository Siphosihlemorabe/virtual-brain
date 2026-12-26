import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ApiClient, Lecture } from "@vb/api-client";
import { Card } from "@vb/ui";
import { type FormEvent, useState } from "react";

// Adding a lecture. Capturing from the extension (F1-F3) is the main way, so it comes first; importing a transcript
// (F24: paste it, or upload a .vtt, .srt, .txt or .docx file, with permission confirmed) stays closed until asked for.
export function ImportForm({
  api,
  courseId,
  onImported,
}: {
  api: ApiClient;
  courseId: string;
  onImported: (lecture: Lecture) => void;
}) {
  const queryClient = useQueryClient();
  const [mode, setMode] = useState<"paste" | "upload">("paste");
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [permission, setPermission] = useState(false);

  const save = useMutation({
    mutationFn: async (): Promise<Lecture> => {
      const path = { params: { path: { course_id: courseId } } };
      const result =
        mode === "paste"
          ? await api.POST("/v1/courses/{course_id}/lectures/paste", {
              ...path,
              body: { title, text, permission_confirmed: permission },
            })
          : await api.POST("/v1/courses/{course_id}/lectures/upload", {
              ...path,
              body: uploadForm(title, permission, file) as never, // sent as-is: the browser sets the upload headers
            });
      if (!result.data) throw new Error(errorMessage(result.error));
      return result.data;
    },
    onSuccess: (lecture) => {
      setTitle("");
      setText("");
      setFile(null);
      void queryClient.invalidateQueries({ queryKey: ["lectures", courseId] });
      onImported(lecture);
    },
  });

  const ready = title.trim() !== "" && permission && (mode === "paste" ? text.trim() !== "" : file !== null);

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate();
  }

  return (
    <Card title="Add a lecture">
      <p>
        Open the lecture in Chrome, click the Virtual Brain icon and press Start. Its questions appear here under
        Lectures; no transcript needed.
      </p>
      <details className="mt-4">
        <summary className="cursor-pointer font-medium text-slate-900">Already have a transcript? Import it</summary>
        <form onSubmit={submit} className="mt-3 space-y-3">
          <div className="flex gap-2" role="group" aria-label="How to import">
            {(["paste", "upload"] as const).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                aria-pressed={mode === m}
                className={`rounded-lg px-3 py-1 ${mode === m ? "bg-slate-900 text-white" : "bg-slate-100"}`}
              >
                {m === "paste" ? "Paste text" : "Upload a file"}
              </button>
            ))}
          </div>

          <label className="block">
            Lecture title
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
            />
          </label>

          {mode === "paste" ? (
            <label className="block">
              Transcript (plain text, or VTT/SRT captions)
              <textarea
                value={text}
                onChange={(e) => setText(e.target.value)}
                rows={8}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
              />
            </label>
          ) : (
            <label className="block">
              Transcript file (.vtt, .srt, .txt or .docx)
              <input
                type="file"
                accept=".vtt,.srt,.txt,.docx"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                className="mt-1 block"
              />
            </label>
          )}

          <label className="flex items-start gap-2">
            <input type="checkbox" checked={permission} onChange={(e) => setPermission(e.target.checked)} />
            <span>
              I have permission to use this transcript for my own study. It may contain other people&apos;s words.
            </span>
          </label>

          <button
            type="submit"
            disabled={!ready || save.isPending}
            className="rounded-lg bg-slate-900 px-4 py-2 text-white disabled:opacity-40"
          >
            {save.isPending ? "Importing…" : "Import"}
          </button>
          {save.isError && <p className="text-red-700">{save.error.message}</p>}
        </form>
      </details>
    </Card>
  );
}

function uploadForm(title: string, permission: boolean, file: File | null): FormData {
  const form = new FormData();
  form.append("title", title);
  form.append("permission_confirmed", String(permission));
  if (file) form.append("file", file);
  return form;
}

// FastAPI errors look like {"detail": "message"} (or a list of field problems for validation errors).
function errorMessage(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "The transcript could not be imported.";
}
