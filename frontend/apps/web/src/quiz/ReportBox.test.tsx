import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient, type ItemReport } from "@vb/api-client";
import { describe, expect, it, vi } from "vitest";

import { ReportBox } from "./ReportBox";

function report(overrides: Partial<ItemReport>): ItemReport {
  return {
    id: "rep-1",
    item_id: "item-1",
    learner_id: "me",
    reason: "Two options are both right.",
    outcome: "pending",
    reviewer_note: null,
    resolved_at: null,
    ...overrides,
  };
}

// A fake API: POST records the report; each GET answers with the next outcome in `outcomes`.
function fakeServer(outcomes: ItemReport[]) {
  const posted: unknown[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    if (request.method === "POST") {
      posted.push(await request.json());
      return new Response(JSON.stringify(report({})), { status: 202 });
    }
    return new Response(JSON.stringify(outcomes.length > 1 ? outcomes.shift() : outcomes[0]), { status: 200 });
  };
  return { posted, api: createApiClient("http://api.test", fetchImpl) };
}

function renderBox(outcomes: ItemReport[], onReported = vi.fn()) {
  const server = fakeServer(outcomes);
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ReportBox api={server.api} itemId="item-1" onReported={onReported} pollMs={10} />
    </QueryClientProvider>,
  );
  return { server, onReported };
}

function send(reason: string) {
  fireEvent.click(screen.getByRole("button", { name: "This is wrong" }));
  fireEvent.change(screen.getByLabelText(/What's wrong/), { target: { value: reason } });
  fireEvent.click(screen.getByRole("button", { name: "Send to the Reviewer" }));
}

describe("ReportBox (F20)", () => {
  it("sends the reason and says the Reviewer is checking", async () => {
    const { server, onReported } = renderBox([report({})]);
    send("Two options are both right.");
    expect(await screen.findByText(/The Reviewer is checking it/)).toBeInTheDocument();
    expect(server.posted).toEqual([{ reason: "Two options are both right." }]);
    expect(onReported).toHaveBeenCalled();
  });

  it("an empty reason is sent as none", async () => {
    const { server } = renderBox([report({})]);
    send("   ");
    await vi.waitFor(() => expect(server.posted).toEqual([{ reason: null }]));
  });

  it("thanks you when the question was wrong", async () => {
    renderBox([report({}), report({ outcome: "ai_wrong", reviewer_note: "The quote doesn't support it." })]);
    send("It's wrong.");
    expect(await screen.findByText(/You were right: this question was wrong/)).toBeInTheDocument();
    expect(screen.getByText("The quote doesn't support it.")).toBeInTheDocument();
  });

  it("explains when the question stands", async () => {
    renderBox([report({ outcome: "learner_wrong", reviewer_note: "The quote says AWS." })]);
    send("I disagree.");
    expect(await screen.findByText(/The Reviewer checked: the question stands/)).toBeInTheDocument();
    expect(screen.getByText("The quote says AWS.")).toBeInTheDocument();
  });

  it("says an unclear question won't count", async () => {
    renderBox([report({ outcome: "unclear", reviewer_note: "It can't be settled." })]);
    send("Ambiguous.");
    expect(await screen.findByText(/won't count/)).toBeInTheDocument();
  });
});
