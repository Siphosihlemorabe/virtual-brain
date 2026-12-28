import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { createApiClient } from "@vb/api-client";
import { describe, expect, it } from "vitest";

import { Explanation } from "./Explanation";

// A fake API: the explanation is "preparing" for the first `wait` asks, then `final`; records what was asked.
function fakeServer(wait: number, final: { status: string; text: string | null }) {
  const asked: string[] = [];
  const fetchImpl: typeof fetch = async (input) => {
    const request = input as Request;
    asked.push(`${request.method} ${new URL(request.url).pathname}`);
    const body = asked.length <= wait ? { status: "preparing", text: null } : final;
    return new Response(JSON.stringify(body), { status: request.method === "POST" ? 202 : 200 });
  };
  return { asked, api: createApiClient("http://api.test", fetchImpl) };
}

function renderIt(server: ReturnType<typeof fakeServer>) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Explanation api={server.api} itemId="i-1" chosen={1} pollMs={10} />
    </QueryClientProvider>,
  );
}

describe("explain my mistake (F31)", () => {
  it("asks for the explanation, says it is being written, then shows it", async () => {
    const server = fakeServer(1, { status: "ready", text: "You chose the customer, but the lecture says AWS." });
    renderIt(server);
    expect(await screen.findByText("Explaining…")).toBeInTheDocument();
    expect(await screen.findByText("You chose the customer, but the lecture says AWS.")).toBeInTheDocument();
    expect(server.asked[0]).toBe("POST /v1/items/i-1/explanations");
    expect(server.asked.slice(1).every((a) => a === "GET /v1/items/i-1/explanations/1")).toBe(true);
  });

  it("shows nothing extra when the explanation failed its check (the quote is shown anyway)", async () => {
    const server = fakeServer(1, { status: "unavailable", text: null });
    renderIt(server);
    await screen.findByText("Explaining…");
    await expect.poll(() => screen.queryByText("Explaining…")).toBeNull();
    expect(server.asked.length).toBeGreaterThan(1);
  });
});
