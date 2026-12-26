import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { SpotTheError } from "./SpotTheError";

const STATEMENT =
  "One thing in this statement is wrong: “AWS is responsible for security in the cloud” What should it say instead?";
const QUESTION = {
  item_id: "i-9",
  question: STATEMENT,
  options: [
    { index: 0, text: "of the cloud" },
    { index: 1, text: "of the code" },
  ],
  spot_error: true,
};
const RESULT = {
  correct: true,
  confident_error: false,
  chosen_text: "of the cloud",
  key_index: 0,
  key_text: "of the cloud",
  cited_quote: "AWS is responsible for security of the cloud",
  cited_start_s: 5,
  cited_end_s: 10,
  screenshot_id: null,
  note_id: null,
  planted: { wrong: "in the cloud", right: "of the cloud" },
};

// A fake API: the round (empty, preparing, or with one statement) and the answer; records what was asked.
function fakeServer(round: { preparing: boolean; questions: (typeof QUESTION)[] }) {
  const asked: string[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    const path = new URL(request.url).pathname;
    asked.push(`${request.method} ${path}`);
    if (path.endsWith("/attempts")) return new Response(JSON.stringify(RESULT), { status: 201 });
    if (request.method === "POST")
      return new Response(JSON.stringify({ preparing: true, questions: [] }), { status: 202 });
    return new Response(JSON.stringify(round));
  };
  return { asked, api: createApiClient("http://api.test", fetchImpl) };
}

function renderCard(round: { preparing: boolean; questions: (typeof QUESTION)[] }) {
  const server = fakeServer(round);
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <SpotTheError api={server.api} courseId="c-1" />
    </QueryClientProvider>,
  );
  return server;
}

describe("Spot the error (F19)", () => {
  it("explains the round and asks for one only when you press the button", async () => {
    const { asked } = renderCard({ preparing: false, questions: [] });
    expect(await screen.findByText(/one fact is wrong/)).toBeInTheDocument();
    expect(asked).toEqual(["GET /v1/courses/c-1/spot-the-error"]);
    fireEvent.click(screen.getByRole("button", { name: "Make a round" }));
    expect(await screen.findByText(/Preparing a round/)).toBeInTheDocument();
    expect(asked).toContain("POST /v1/courses/c-1/spot-the-error");
  });

  it("is labelled as Spot the error, apart from the quiz", async () => {
    renderCard({ preparing: false, questions: [QUESTION] });
    expect(await screen.findByText("Spot the error · question 1 of 1")).toBeInTheDocument();
    expect(screen.getByText(STATEMENT)).toBeInTheDocument();
  });

  it("ends by showing what was changed, the quote and where it was said", async () => {
    renderCard({ preparing: false, questions: [QUESTION] });
    fireEvent.click(await screen.findByRole("button", { name: "Fairly sure" }));
    fireEvent.click(screen.getByRole("button", { name: "of the cloud" }));
    expect(await screen.findByText("It said “in the cloud”; the lecture says “of the cloud”.")).toBeInTheDocument();
    expect(screen.getByText(/AWS is responsible for security of the cloud/)).toBeInTheDocument();
    expect(screen.getByText("Rewatch 0:05–0:10")).toBeInTheDocument();
  });
});
