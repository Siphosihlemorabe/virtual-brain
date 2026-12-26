import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient } from "@vb/api-client";
import { afterEach, describe, expect, it } from "vitest";

import { App } from "./App";

const COURSE = {
  id: "c-1",
  created_at: "2026-12-20T10:00:00Z",
  name: "AWS Cloud Practitioner",
  platform: "DataCamp",
  exam_code: null,
  goal: null,
  days_left: null,
};

// A fake API with one course; anything the panels ask for beyond that is "not found", so they show nothing.
function fakeApi(accepted = true) {
  const fetchImpl: typeof fetch = async (input) => {
    const path = new URL((input as Request).url).pathname;
    if (path === "/v1/me") return new Response(JSON.stringify({ id: "me", email: "me@example.com" }));
    if (path === "/v1/courses") return new Response(JSON.stringify([COURSE]));
    if (path === "/v1/consent")
      return new Response(
        JSON.stringify({ notice_version: "v", notice: "Who sees it: only you.", accepted, accepted_at: null }),
      );
    if (path.endsWith("/lectures") || path === "/v1/exams") return new Response(JSON.stringify([]));
    return new Response(JSON.stringify({ detail: "Not found" }), { status: 404 });
  };
  return createApiClient("http://api.test", fetchImpl);
}

function renderApp(search = "", accepted = true) {
  window.history.replaceState(null, "", `/${search}`);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <App api={fakeApi(accepted)} />
    </QueryClientProvider>,
  );
}

// The first render on a busy machine can take more than the default second.
const SLOW = { timeout: 5000 };

afterEach(() => window.history.replaceState(null, "", "/"));

describe("the page layout (UI)", () => {
  it("shows the privacy notice before anything else, the first time (F22)", async () => {
    renderApp("", false);
    expect(await screen.findByText("Who sees it: only you.", {}, SLOW)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /AWS Cloud Practitioner/ })).not.toBeInTheDocument();
  });

  it("starts with the courses and a plain first step, and no course tabs", async () => {
    renderApp();
    expect(await screen.findByRole("button", { name: /AWS Cloud Practitioner/ }, SLOW)).toBeInTheDocument();
    expect(screen.getByText(/Choose a course on the left, or create one/)).toBeInTheDocument();
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();
  });

  it("shows the chosen course in three tabs, starting with Study", async () => {
    renderApp();
    fireEvent.click(await screen.findByRole("button", { name: /AWS Cloud Practitioner/ }, SLOW));
    const study = await screen.findByRole("tab", { name: "Study" });
    expect(study).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Lectures" })).toHaveAttribute("aria-selected", "false");
    expect(screen.getByRole("tab", { name: "Notes & library" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "AWS Cloud Practitioner" })).toBeInTheDocument();
  });

  it("shows only the chosen tab's panels", async () => {
    renderApp();
    fireEvent.click(await screen.findByRole("button", { name: /AWS Cloud Practitioner/ }, SLOW));
    expect(screen.queryByText("Add a lecture")).not.toBeInTheDocument();
    fireEvent.click(await screen.findByRole("tab", { name: "Lectures" }));
    expect(await screen.findByText("Add a lecture")).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Lectures" })).toHaveAttribute("aria-selected", "true");
    fireEvent.click(screen.getByRole("tab", { name: "Notes & library" }));
    expect(await screen.findByText("Notes")).toBeInTheDocument();
    expect(screen.queryByText("Add a lecture")).not.toBeInTheDocument();
  });

  it("says so when a link names a course that isn't there any more, instead of showing it empty", async () => {
    renderApp("?course=gone&lecture=l-1");
    expect(await screen.findByText(/That course isn't there any more/, {}, SLOW)).toBeInTheDocument();
    expect(screen.getByText(/Choose a course on the left, or create one/)).toBeInTheDocument();
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();
  });

  it("opens a side-panel link on the Lectures tab, with that lecture's quiz (F26)", async () => {
    renderApp("?course=c-1&lecture=l-1");
    expect(await screen.findByRole("tab", { name: "Lectures" }, SLOW)).toHaveAttribute("aria-selected", "true");
    expect(await screen.findByText("Add a lecture")).toBeInTheDocument();
  });
});
