import { describe, expect, it } from "vitest";

import { initialSelection } from "./selection";

describe("initialSelection (F26): opening the web app at a lecture's quiz", () => {
  it("reads the course and lecture from the address", () => {
    expect(initialSelection("?course=c-1&lecture=l-1")).toEqual({ courseId: "c-1", lectureId: "l-1" });
  });

  it("takes a course alone, and ignores a lecture without its course", () => {
    expect(initialSelection("?course=c-1")).toEqual({ courseId: "c-1", lectureId: null });
    expect(initialSelection("?lecture=l-1")).toEqual({ courseId: null, lectureId: null });
    expect(initialSelection("")).toEqual({ courseId: null, lectureId: null });
  });
});
