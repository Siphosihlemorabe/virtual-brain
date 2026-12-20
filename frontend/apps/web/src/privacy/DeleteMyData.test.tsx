import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient } from "@vb/api-client";
import { describe, expect, it, vi } from "vitest";

import { DeleteMyData } from "./DeleteMyData";

const DELETED = { course: 2, lecture: 3, segment: 9, item: 14, attempt: 20, note: 1, screenshot: 0, learner: 1 };

// A fake API that records each request and answers DELETE /v1/me with what was deleted.
function fakeServer() {
  const asked: string[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    asked.push(`${request.method} ${new URL(request.url).pathname}`);
    return new Response(JSON.stringify({ deleted: DELETED }));
  };
  return { asked, api: createApiClient("http://api.test", fetchImpl) };
}

function renderCard() {
  const server = fakeServer();
  const onDeleted = vi.fn();
  render(
    <QueryClientProvider client={new QueryClient()}>
      <DeleteMyData api={server.api} onDeleted={onDeleted} />
    </QueryClientProvider>,
  );
  return { ...server, onDeleted };
}

describe("delete my data (F16)", () => {
  it("asks first, and deletes nothing until you type delete and confirm", () => {
    const { asked } = renderCard();
    fireEvent.click(screen.getByRole("button", { name: "Delete all my data" }));
    expect(screen.getByText(/can't be undone/)).toBeInTheDocument();
    const confirm = screen.getByRole("button", { name: "Delete everything" });
    expect(confirm).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Type delete to confirm/), { target: { value: "delete" } });
    expect(confirm).toBeEnabled();
    expect(asked).toEqual([]);
  });

  it("says what was deleted, in plain words", async () => {
    const { asked, onDeleted } = renderCard();
    fireEvent.click(screen.getByRole("button", { name: "Delete all my data" }));
    fireEvent.change(screen.getByLabelText(/Type delete to confirm/), { target: { value: "delete" } });
    fireEvent.click(screen.getByRole("button", { name: "Delete everything" }));

    expect(
      await screen.findByText(/Deleted 2 courses, 3 lectures, 9 transcript parts, 14 questions/),
    ).toBeInTheDocument();
    expect(screen.getByText(/20 answers, 1 note/)).toBeInTheDocument();
    expect(screen.queryByText(/screenshot/)).not.toBeInTheDocument(); // nothing to say about what you didn't have
    expect(asked).toEqual(["DELETE /v1/me"]);
    expect(onDeleted).toHaveBeenCalled();
  });

  it("can be called off", () => {
    const { asked } = renderCard();
    fireEvent.click(screen.getByRole("button", { name: "Delete all my data" }));
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("button", { name: "Delete everything" })).not.toBeInTheDocument();
    expect(asked).toEqual([]);
  });
});
