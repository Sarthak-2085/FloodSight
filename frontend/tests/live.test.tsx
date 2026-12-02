// @vitest-environment jsdom
import React from "react";
import { expect, it, vi } from "vitest";
import { render, screen, cleanup, waitFor } from "@testing-library/react";
import App from "../src/App";
it.skipIf(!process.env.FLOODSIGHT_TEST_API)(
  "renders FastAPI responses in the React application",
  async () => {
    const origin = process.env.FLOODSIGHT_TEST_API!;
    const originalFetch = globalThis.fetch;
    vi.stubGlobal("fetch", (path: string) => originalFetch(origin + path));
    vi.stubGlobal(
      "ResizeObserver",
      class {
        observe() {}
        disconnect() {}
      },
    );
    Object.defineProperty(window.SVGSVGElement.prototype, "createSVGRect", {
      value: () => ({}),
    });
    const d = await (await originalFetch(origin + "/api/dashboard")).json();
    try {
      render(<App />);
      expect(await screen.findByText("Zone distribution")).toBeTruthy();
      expect(
        screen.getByText(
          d.area.toLocaleString("en-IN", { maximumFractionDigits: 1 }),
        ),
      ).toBeTruthy();
      await waitFor(() => expect(document.querySelectorAll("path.leaflet-interactive")).toHaveLength(d.zones));
    } finally {
      cleanup();
      vi.unstubAllGlobals();
    }
  },
);
