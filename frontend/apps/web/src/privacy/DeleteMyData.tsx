import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ApiClient } from "@vb/api-client";
import { Card } from "@vb/ui";
import { useState } from "react";

import { ReadNotice } from "./PrivacyNotice";

// What the learner had, in their words; the rest (the Brain's rows, consent, and so on) goes without a mention.
const WORDS: [table: string, one: string, many: string][] = [
  ["course", "course", "courses"],
  ["lecture", "lecture", "lectures"],
  ["segment", "transcript part", "transcript parts"],
  ["item", "question", "questions"],
  ["attempt", "answer", "answers"],
  ["note", "note", "notes"],
  ["screenshot", "screenshot", "screenshots"],
  ["course_quiz", "course quiz", "course quizzes"],
];

// Delete my data (F16): one action removes everything about you. Asked on the page (type "delete"), not in a
// browser dialog, so it can't be confirmed by an accidental Enter; then it says what went.
export function DeleteMyData({ api, onDeleted }: { api: ApiClient; onDeleted: () => void }) {
  const queryClient = useQueryClient();
  const [asking, setAsking] = useState(false);
  const [typed, setTyped] = useState("");
  const remove = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.DELETE("/v1/me");
      if (error || !data) throw new Error("Could not delete your data. Nothing you can see has changed; try again.");
      return data.deleted;
    },
    onSuccess: () => {
      setAsking(false);
      setTyped("");
      void queryClient.resetQueries(); // nothing cached about you is true any more: the page asks again
      onDeleted();
    },
  });

  return (
    <Card title="Your data">
      {remove.data ? (
        <p>{describe(remove.data)}</p>
      ) : (
        <p className="mb-3 text-sm">
          Everything is kept until you delete it: transcripts, questions, answers, notes and screenshots.
        </p>
      )}
      {!asking && (
        <button
          type="button"
          onClick={() => setAsking(true)}
          className="mt-2 rounded-lg border border-red-300 px-3 py-2 text-sm text-red-700 hover:bg-red-50"
        >
          Delete all my data
        </button>
      )}
      {asking && (
        <div className="mt-2 space-y-2 rounded-lg border border-red-300 bg-red-50 p-3 text-sm">
          <p>
            This deletes all your courses, lectures, transcripts, questions, answers, your Brain, notes and screenshots.
            It can't be undone.
          </p>
          <label className="block">
            Type delete to confirm
            <input
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2"
            />
          </label>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={typed.trim().toLowerCase() !== "delete" || remove.isPending}
              onClick={() => remove.mutate()}
              className="rounded-lg bg-red-700 px-3 py-2 text-white disabled:opacity-40"
            >
              Delete everything
            </button>
            <button
              type="button"
              onClick={() => {
                setAsking(false);
                setTyped("");
              }}
              className="rounded-lg px-3 py-2 hover:bg-white"
            >
              Cancel
            </button>
          </div>
          {remove.isError && <p className="text-red-700">{remove.error.message}</p>}
        </div>
      )}
      <ReadNotice api={api} />
    </Card>
  );
}

function describe(deleted: Record<string, number>): string {
  const parts = WORDS.filter(([table]) => (deleted[table] ?? 0) > 0).map(
    ([table, one, many]) => `${deleted[table]} ${deleted[table] === 1 ? one : many}`,
  );
  return parts.length === 0
    ? "Done: there was nothing stored about you."
    : `Deleted ${parts.join(", ")}, and your Brain.`;
}
