import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { type AnswerResult, createApiClient, type QuizQuestion } from "@vb/api-client";
import { describe, expect, it, vi } from "vitest";

import { QuizPanel } from "./QuizPanel";

const QUESTIONS: QuizQuestion[] = [
  {
    item_id: "item-1",
    question: "Who secures the hardware that runs the cloud?",
    options: [
      { index: 2, text: "Both equally" },
      { index: 0, text: "AWS" },
      { index: 3, text: "Neither" },
      { index: 1, text: "The customer" },
    ],
    spot_error: false,
  },
  {
    item_id: "item-2",
    question: "What does elasticity let you do?",
    options: [{ index: 0, text: "Scale" }],
    spot_error: false,
  },
];

function result(overrides: Partial<AnswerResult>): AnswerResult {
  return {
    correct: true,
    confident_error: false,
    chosen_text: "AWS",
    key_index: 0,
    key_text: "AWS",
    cited_quote: "AWS is responsible for security of the cloud",
    cited_start_s: 5,
    cited_end_s: 15,
    screenshot_id: null,
    note_id: null,
    ...overrides,
  };
}

// A fake API: GET answers the questions, POST records what was sent and answers with `answer`.
function fakeServer(answer: AnswerResult) {
  const posted: { url: string; body: unknown }[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    const path = new URL(request.url).pathname;
    if (path.endsWith("/reports") || path.startsWith("/v1/reports/")) {
      const pending = { id: "rep-1", item_id: "item-1", learner_id: "me", reason: null, outcome: "pending" };
      return new Response(JSON.stringify({ ...pending, reviewer_note: null, resolved_at: null }), { status: 202 });
    }
    if (request.method === "POST") {
      posted.push({ url: new URL(request.url).pathname, body: await request.json() });
      return new Response(JSON.stringify(answer), { status: 201 });
    }
    return new Response(JSON.stringify(QUESTIONS), { status: 200 });
  };
  return { posted, api: createApiClient("http://api.test", fetchImpl) };
}

function renderQuiz(answer: AnswerResult, now?: () => number) {
  const server = fakeServer(answer);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <QuizPanel api={server.api} lectureId="lec-1" now={now} />
    </QueryClientProvider>,
  );
  return server;
}

describe("QuizPanel (F7)", () => {
  it("asks how sure you are before showing any option", async () => {
    renderQuiz(result({}));
    expect(await screen.findByText(QUESTIONS[0]!.question)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sure" })).toBeInTheDocument();
    expect(screen.queryByText("AWS")).toBeNull(); // options are not on the page yet

    fireEvent.click(screen.getByRole("button", { name: "Fairly sure" }));
    expect(screen.getByRole("button", { name: "AWS" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sure" })).toBeNull(); // confidence can't be changed afterwards
  });

  it("sends the confidence, the option's own number and the time taken", async () => {
    const clock = [1000, 8500]; // options shown at 1.0 s, answered at 8.5 s
    const server = renderQuiz(result({}), () => clock.shift()!);
    fireEvent.click(await screen.findByRole("button", { name: "Sure" }));
    fireEvent.click(screen.getByRole("button", { name: "AWS" })); // shown second, but its own number is 0

    await vi.waitFor(() => expect(server.posted).toHaveLength(1));
    expect(server.posted[0]).toEqual({
      url: "/v1/items/item-1/attempts",
      body: { confidence: "sure", chosen_index: 0, seconds_taken: 7.5 },
    });
  });

  it("for a question resting on a screenshot, shows that screenshot as the evidence (F21)", async () => {
    renderQuiz(
      result({
        screenshot_id: "shot-1",
        cited_quote: "Guest OS patching: customer",
        cited_start_s: 20,
        cited_end_s: 20,
      }),
    );
    fireEvent.click(await screen.findByRole("button", { name: "Guessing" }));
    fireEvent.click(screen.getByRole("button", { name: "AWS" }));

    const picture = await screen.findByRole("img", { name: "The screenshot this question rests on" });
    expect(picture.getAttribute("src")).toMatch(/\/v1\/screenshots\/shot-1\/image$/);
    expect(screen.getByText(/Text on the screenshot/)).toBeInTheDocument();
    expect(screen.getByText("Rewatch 0:20–0:20")).toBeInTheDocument();
  });

  it("for a question from your own note, says so (F29)", async () => {
    renderQuiz(result({ note_id: "n-1", cited_quote: "S3 = objects" }));
    fireEvent.click(await screen.findByRole("button", { name: "Guessing" }));
    fireEvent.click(screen.getByRole("button", { name: "AWS" }));
    expect(await screen.findByText(/From your note/)).toBeInTheDocument();
  });

  it("for a question resting on the transcript, shows no screenshot", async () => {
    renderQuiz(result({}));
    fireEvent.click(await screen.findByRole("button", { name: "Guessing" }));
    fireEvent.click(screen.getByRole("button", { name: "AWS" }));
    await screen.findByText("Right.");
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("shows right or wrong with the quote and where to rewatch, then moves on", async () => {
    renderQuiz(result({}));
    fireEvent.click(await screen.findByRole("button", { name: "Guessing" }));
    fireEvent.click(screen.getByRole("button", { name: "AWS" }));

    expect(await screen.findByText("Right.")).toBeInTheDocument();
    expect(screen.getByText(/AWS is responsible for security of the cloud/)).toBeInTheDocument();
    expect(screen.getByText("Rewatch 0:05–0:15")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Next question" }));
    expect(await screen.findByText(QUESTIONS[1]!.question)).toBeInTheDocument();
  });

  it("makes a confident error stand out", async () => {
    renderQuiz(result({ correct: false, confident_error: true, chosen_text: "The customer" }));
    fireEvent.click(await screen.findByRole("button", { name: "Sure" }));
    fireEvent.click(screen.getByRole("button", { name: "The customer" }));

    const banner = await screen.findByRole("alert");
    expect(banner).toHaveTextContent("You were sure, but the answer is AWS.");
  });

  it("lets you report a question before answering, then move on", async () => {
    renderQuiz(result({}));
    expect(await screen.findByText(QUESTIONS[0]!.question)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "This is wrong" }));
    fireEvent.click(screen.getByRole("button", { name: "Send to the Reviewer" }));

    expect(await screen.findByText(/The Reviewer is checking it/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sure" })).toBeNull(); // no answer to a disputed question
    fireEvent.click(screen.getByRole("button", { name: "Next question" }));
    expect(await screen.findByText(QUESTIONS[1]!.question)).toBeInTheDocument();
  });

  it("in review mode, asks the course's due questions", async () => {
    const fetched: string[] = [];
    const fetchImpl: typeof fetch = async (input) => {
      fetched.push(new URL((input as Request).url).pathname);
      return new Response(JSON.stringify([]), { status: 200 });
    };
    render(
      <QueryClientProvider client={new QueryClient()}>
        <QuizPanel api={createApiClient("http://api.test", fetchImpl)} reviewCourseId="course-1" />
      </QueryClientProvider>,
    );
    expect(await screen.findByText(/Nothing to review right now/)).toBeInTheDocument();
    expect(fetched).toEqual(["/v1/courses/course-1/reviews"]);
  });
});
