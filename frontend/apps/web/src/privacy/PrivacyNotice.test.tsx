import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { createApiClient } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { NoticeGate, ReadNotice } from "./PrivacyNotice";

const NOTICE = "What is captured\n- Only the browser tab you choose.\n\nWho sees it\n- Only you.";

// A fake API: the notice, accepted or not; records what was asked and accepted.
function fakeServer(accepted: boolean) {
  const asked: string[] = [];
  let consented = accepted;
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    asked.push(`${request.method} ${new URL(request.url).pathname}`);
    if (request.method === "POST") {
      consented = true;
      return new Response(JSON.stringify({}), { status: 201 });
    }
    const body = { notice_version: "privacy-2026-12", notice: NOTICE, accepted: consented, accepted_at: null };
    return new Response(JSON.stringify(body));
  };
  return { asked, api: createApiClient("http://api.test", fetchImpl) };
}

function renderWith(ui: (api: ReturnType<typeof fakeServer>["api"]) => React.ReactNode, accepted: boolean) {
  const server = fakeServer(accepted);
  render(<QueryClientProvider client={new QueryClient()}>{ui(server.api)}</QueryClientProvider>);
  return server;
}

describe("the privacy notice (F22)", () => {
  it("is shown before first use, and nothing else until you accept it", async () => {
    const { asked } = renderWith(
      (api) => (
        <NoticeGate api={api}>
          <p>Your courses</p>
        </NoticeGate>
      ),
      false,
    );
    expect(await screen.findByText(/Only the browser tab you choose/)).toBeInTheDocument();
    expect(screen.queryByText("Your courses")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "I understand, continue" }));

    expect(await screen.findByText("Your courses")).toBeInTheDocument();
    expect(asked).toContain("POST /v1/consent");
  });

  it("lets you straight in once accepted", async () => {
    renderWith(
      (api) => (
        <NoticeGate api={api}>
          <p>Your courses</p>
        </NoticeGate>
      ),
      true,
    );
    expect(await screen.findByText("Your courses")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "I understand, continue" })).not.toBeInTheDocument();
  });

  it("can be read again at any time, and is only fetched when opened", async () => {
    const { asked } = renderWith((api) => <ReadNotice api={api} />, true);
    expect(asked).toEqual([]);
    fireEvent.click(screen.getByText("Read the privacy notice"));
    expect(await screen.findByText(/Only you\./)).toBeInTheDocument();
  });
});
