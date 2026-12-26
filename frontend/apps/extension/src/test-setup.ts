// Readable matchers such as expect(element).toBeInTheDocument(), and a clean page for every test.
import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

afterEach(() => cleanup());
