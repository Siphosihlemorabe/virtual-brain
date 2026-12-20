// The typed API client. Every path, parameter and response type comes from the generated schema.ts,
// so a backend change that breaks the frontend fails to compile instead of failing at run time.
import createClient from "openapi-fetch";

import type { components, paths } from "./schema";

export type Learner = components["schemas"]["Learner"];
export type Course = components["schemas"]["Course"];
export type Goal = components["schemas"]["Goal"];
export type LectureFitView = components["schemas"]["LectureFitView"];
export type Note = components["schemas"]["Note"];
export type Library = components["schemas"]["Library"];
export type SearchResult = components["schemas"]["SearchResult"];
export type Lecture = components["schemas"]["Lecture"];
export type Segment = components["schemas"]["Segment"];
export type SegmentProgress = components["schemas"]["SegmentProgress"];
export type LectureConcept = components["schemas"]["LectureConcept"];
export type QuizQuestion = components["schemas"]["QuizQuestion"];
export type AnswerResult = components["schemas"]["AnswerResult"];
export type ItemReport = components["schemas"]["ItemReport"];
export type BrainSummary = components["schemas"]["BrainSummary"];
export type Screenshot = components["schemas"]["Screenshot"];
export type Capture = components["schemas"]["Capture"];
export type ScreenLabelQuality = components["schemas"]["ScreenLabelQuality"];
export type BrainNode = components["schemas"]["BrainNode"];

export function createApiClient(baseUrl: string, fetchImpl?: typeof fetch) {
  // fetchImpl lets tests answer requests without a real server.
  return createClient<paths>({ baseUrl, fetch: fetchImpl });
}

export type ApiClient = ReturnType<typeof createApiClient>;
