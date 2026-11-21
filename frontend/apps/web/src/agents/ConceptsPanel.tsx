import { useQuery } from "@tanstack/react-query";
import type { ApiClient, LectureConcept } from "@vb/api-client";
import { Card } from "@vb/ui";

// The concepts a lecture taught (F4), with their exam task (F18), live questions and prerequisites.
export function ConceptsPanel({ api, lectureId }: { api: ApiClient; lectureId: string }) {
  const concepts = useQuery({
    queryKey: ["concepts", lectureId],
    queryFn: async () =>
      (await api.GET("/v1/lectures/{lecture_id}/concepts", { params: { path: { lecture_id: lectureId } } })).data ?? [],
  });

  return (
    <Card title="Concepts">
      {concepts.data?.length === 0 && <p>No new concepts in this lecture yet.</p>}
      <ul className="space-y-2">
        {concepts.data?.map((concept) => (
          <li key={concept.id}>
            <p className="font-semibold text-slate-900">{concept.name}</p>
            <p className="text-sm">{concept.summary}</p>
            <p className="text-sm text-slate-600">{details(concept)}</p>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function details(concept: LectureConcept): string {
  const exam = concept.task_statement ? `Exam task ${concept.task_statement}` : "Outside the exam outline";
  const n = concept.live_questions;
  const questions = n === 0 ? "no questions yet" : `${n} question${n === 1 ? "" : "s"}`;
  const needs = concept.requires.length > 0 ? ` · needs ${concept.requires.join(", ")}` : "";
  return `${exam} · ${questions}${needs}`;
}
