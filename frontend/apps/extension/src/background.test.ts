// @vitest-environment node
// The background worker's part in capturing a tab (F2). Chrome only lets an extension capture a tab after the
// learner clicks its icon on that tab, and only if the click reaches the worker: opening the side panel straight
// from the icon (openPanelOnActionClick) skips that, and Chrome then refuses with "has not been invoked".
import { beforeAll, describe, expect, it, vi } from "vitest";

import type { StreamIdReply } from "./messages";

type Listener = (...args: never[]) => unknown;

// A fake of the few Chrome calls the worker makes; each test drives one of its listeners.
const clicked: Listener[] = [];
const messaged: Listener[] = [];
const panelBehaviours: unknown[] = []; // a plain list: it keeps what the worker did when it loaded
let lastError: { message: string } | undefined;
const fakeChrome = {
  sidePanel: {
    setPanelBehavior: async (behaviour: unknown) => void panelBehaviours.push(behaviour),
    open: vi.fn(async () => undefined),
  },
  action: {
    onClicked: { addListener: (listener: Listener) => clicked.push(listener) },
    setBadgeText: vi.fn(),
    setBadgeBackgroundColor: vi.fn(),
  },
  runtime: {
    onMessage: { addListener: (listener: Listener) => messaged.push(listener) },
    sendMessage: vi.fn(async () => undefined),
    get lastError() {
      return lastError;
    },
  },
  tabCapture: {
    getMediaStreamId: vi.fn((_options: { targetTabId: number }, callback: (id: string) => void) =>
      callback(lastError ? "" : "stream-7"),
    ),
  },
  offscreen: { hasDocument: vi.fn(async () => true), createDocument: vi.fn(), closeDocument: vi.fn() },
};

beforeAll(async () => {
  vi.stubGlobal("chrome", fakeChrome);
  await import("./background");
});

/** Sends the worker a message the way the side panel does, and waits for its reply. */
function askForStreamId(tabId: number): Promise<StreamIdReply> {
  return new Promise((resolve) => {
    const keepsChannelOpen = messaged[0]!({ type: "stream-id", tabId } as never, {} as never, resolve as never);
    expect(keepsChannelOpen).toBe(true); // the reply comes later, so Chrome must keep the channel open
  });
}

describe("background worker (F2)", () => {
  it("doesn't let the icon open the panel by itself, so the click reaches the worker", () => {
    // Chrome remembers this setting across updates, so it is set to false explicitly, not just left out.
    expect(panelBehaviours).toEqual([{ openPanelOnActionClick: false }]);
  });

  it("opens the side panel itself when the icon is clicked, and tells the panel which tab (F30)", () => {
    fakeChrome.runtime.sendMessage.mockClear();
    clicked[0]!({ id: 3, windowId: 9 } as never);
    expect(fakeChrome.sidePanel.open).toHaveBeenCalledWith({ windowId: 9 });
    expect(fakeChrome.runtime.sendMessage).toHaveBeenCalledWith({ type: "icon-clicked", tabId: 3 });
  });

  it("makes the capture id for the tab the panel names, so the recorder page can use it", async () => {
    lastError = undefined;
    expect(await askForStreamId(3)).toEqual({ streamId: "stream-7" });
    expect(fakeChrome.tabCapture.getMediaStreamId).toHaveBeenCalledWith({ targetTabId: 3 }, expect.any(Function));
  });

  it("passes 'Add screenshot' on to the recorder (F21)", () => {
    fakeChrome.runtime.sendMessage.mockClear();
    messaged[0]!({ type: "screenshot" } as never, {} as never, (() => undefined) as never);
    expect(fakeChrome.runtime.sendMessage).toHaveBeenCalledWith({ target: "offscreen", type: "screenshot" });
  });

  it("turns Chrome's refusal into a plain instruction", async () => {
    lastError = {
      message:
        "Extension has not been invoked for the current page (see activeTab permission). Chrome pages cannot be captured.",
    };
    expect(await askForStreamId(4)).toEqual({
      error: "Click the Virtual Brain icon while you're on the lecture's tab, then press Start.",
    });
  });
});
