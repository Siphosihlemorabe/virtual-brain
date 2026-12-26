import { useQuery } from "@tanstack/react-query";
import type { ApiClient, Library, SearchResult } from "@vb/api-client";
import { Card } from "@vb/ui";
import { type FormEvent, useState } from "react";

import { screenshotUrl } from "../api";
import { clock } from "../courses/LecturesPanel";
import { QuizPanel } from "../quiz/QuizPanel";

type Section = Library["sections"][number];

// The study library (F29): the course's material per exam domain (or per concept), each section starting with
// "Test yourself". Research §12.4: material and notes help most as sources for self-testing, not for rereading.
export function LibraryPanel({ api, courseId }: { api: ApiClient; courseId: string }) {
  const library = useQuery({
    queryKey: ["library", courseId],
    queryFn: async () =>
      (await api.GET("/v1/courses/{course_id}/library", { params: { path: { course_id: courseId } } })).data ?? null,
  });
  const [practising, setPractising] = useState<string | null>(null); // the section being practised

  return (
    <Card title="Library">
      <Search api={api} courseId={courseId} />
      {library.data?.sections.length === 0 && (
        <p className="mt-3 text-sm">Nothing here yet: capture a lecture first.</p>
      )}
      <div className="mt-4 space-y-4">
        {library.data?.sections.map((section) => (
          <SectionView
            key={section.key}
            api={api}
            courseId={courseId}
            section={section}
            grouping={library.data!.grouped_by}
            practising={practising === section.key}
            onPractise={() => setPractising(section.key)}
          />
        ))}
      </div>
      {(library.data?.course_notes.length ?? 0) > 0 && (
        <div className="mt-4 text-sm">
          <h3 className="font-semibold text-slate-900">Notes on the whole course</h3>
          <ul className="list-disc pl-5">
            {library.data?.course_notes.map((note) => (
              <li key={note.id}>{note.text}</li>
            ))}
          </ul>
        </div>
      )}
    </Card>
  );
}

function SectionView({
  api,
  courseId,
  section,
  grouping,
  practising,
  onPractise,
}: {
  api: ApiClient;
  courseId: string;
  section: Section;
  grouping: Library["grouped_by"];
  practising: boolean;
  onPractise: () => void;
}) {
  const title = section.weight ? `${section.title} (${Math.round(section.weight * 100)}% of the exam)` : section.title;
  const practice = grouping === "domain" ? { domain: section.key } : { concept: section.key };
  return (
    <section aria-label={title} className="rounded-lg border border-slate-200 p-3 text-sm">
      <h3 className="mb-2 font-semibold text-slate-900">{title}</h3>
      {section.questions > 0 ? (
        <button type="button" onClick={onPractise} className="rounded-lg bg-slate-900 px-3 py-1 text-white">
          Test yourself ({section.questions} question{section.questions === 1 ? "" : "s"})
        </button>
      ) : (
        <p className="text-slate-600">No questions yet to test yourself with.</p>
      )}
      {practising && (
        <div className="mt-2">
          <QuizPanel api={api} practice={{ courseId, ...practice }} />
        </div>
      )}
      <ul className="mt-3 space-y-1">
        {section.concepts.map((c) => (
          <li key={c.id}>
            <span className="font-medium">
              {c.name}
              {c.mastery === null ? " · not answered yet" : ` · ${Math.round(c.mastery * 100)}% learned`}
            </span>
            <span className="block text-slate-600">{c.summary}</span>
          </li>
        ))}
      </ul>
      {section.passages.map((p) => (
        <blockquote key={`${p.lecture_id}-${p.at_s}`} className="mt-2 border-l-4 border-slate-300 pl-3">
          <span className="block text-slate-600">
            {p.lecture_title}
            {p.at_s !== null && ` · ${clock(p.at_s)}`}
          </span>
          {p.text}
        </blockquote>
      ))}
      {section.slides.length > 0 && (
        <div className="mt-2 grid grid-cols-3 gap-2">
          {section.slides.map((s) => (
            <img
              key={s.id}
              src={screenshotUrl(s.id)}
              alt={`Slide at ${clock(s.at_s)}`}
              className="rounded border border-slate-200"
            />
          ))}
        </div>
      )}
      {section.notes.length > 0 && (
        <ul className="mt-2 list-disc pl-5">
          {section.notes.map((note) => (
            <li key={note.id}>{note.text}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

// Plain-text search across the course's transcripts, notes and slide text (search by meaning comes later).
function Search({ api, courseId }: { api: ApiClient; courseId: string }) {
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const results = useQuery({
    queryKey: ["search", courseId, query],
    enabled: query.length >= 2,
    queryFn: async () =>
      (
        await api.GET("/v1/courses/{course_id}/search", {
          params: { path: { course_id: courseId }, query: { q: query } },
        })
      ).data ?? [],
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    setQuery(text.trim());
  }

  return (
    <div>
      <form onSubmit={submit} className="flex items-end gap-2">
        <label className="block flex-1">
          Search this course
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
          />
        </label>
        <button
          type="submit"
          disabled={text.trim().length < 2}
          className="rounded-lg border px-3 py-2 disabled:opacity-50"
        >
          Search
        </button>
      </form>
      {results.data && (
        <ul className="mt-2 space-y-2 text-sm">
          {results.data.length === 0 && <li>Nothing found.</li>}
          {results.data.map((r, i) => (
            <li key={i}>
              <span className="block text-slate-600">{where(r)}</span>
              {r.text}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const KIND_LABEL: Record<SearchResult["kind"], string> = { transcript: "Transcript", note: "Note", slide: "Slide" };

/** "Transcript · Compute and storage · 5:00", "Note · whole course". */
function where(r: SearchResult): string {
  const place = r.lecture_title ?? "whole course";
  return `${KIND_LABEL[r.kind]} · ${place}${r.at_s !== null ? ` · ${clock(r.at_s)}` : ""}`;
}
