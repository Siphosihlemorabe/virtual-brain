import { describe, expect, it } from "vitest";

import { captureErrorMessage, NOT_INVOKED } from "./permission";

describe("captureErrorMessage (F2): what the learner reads when Chrome won't capture a tab", () => {
  it("says what to do when the icon wasn't clicked on this tab (or the page reloaded since)", () => {
    const chromeSays =
      "Extension has not been invoked for the current page (see activeTab permission). Chrome pages cannot be captured.";
    expect(captureErrorMessage(chromeSays)).toBe(NOT_INVOKED);
    expect(NOT_INVOKED).toBe("Click the Virtual Brain icon while you're on the lecture's tab, then press Start.");
  });

  it("passes any other reason on unchanged, so nothing is hidden", () => {
    expect(captureErrorMessage("Cannot capture a tab with an active stream.")).toBe(
      "Cannot capture a tab with an active stream.",
    );
  });
});
