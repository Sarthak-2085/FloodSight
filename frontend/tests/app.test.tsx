// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeAll, expect, it, vi } from "vitest";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { readFileSync } from "node:fs";
import App, { Distribution } from "../src/App";
import { MapView } from "../src/MapView";
import { get } from "../src/api";
const fixture = (name: string) =>
  JSON.parse(
    readFileSync(
      new URL("../public/demo/" + name + ".json", import.meta.url),
      "utf8",
    ),
  );
beforeAll(() => {
  Object.defineProperty(window.SVGSVGElement.prototype, "createSVGRect", {
    value: () => ({}),
  });
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
      unobserve() {}
    },
  );
  window.scrollTo = () => {};
});
afterEach(() => {
  cleanup();
  window.location.hash = "";
  vi.unstubAllGlobals();
});
function observe() {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
      unobserve() {}
    },
  );
}
function fixtures() {
  observe();
  vi.stubGlobal("fetch", async (path: string) => ({
    ok: true,
    json: async () =>
      fixture(
        (path.includes("scope=vasai") ? "vasai/" : "") +
          path.split("/").pop()!.split("?")[0],
      ),
  }));
}
it("renders overview values, navigates, and filters zones", async () => {
  fixtures();
  render(<App />);
  await screen.findByText("5,353.9");
  fireEvent.change(screen.getByLabelText("Study area"), {
    target: { value: "vasai" },
  });
  await screen.findByText("216.1");
  expect(screen.getByText("Zone distribution")).toBeTruthy();
  fireEvent.click(screen.getByRole("link", { name: "Analysis" }));
  await screen.findByText("Zone comparison");
  fireEvent.change(screen.getByLabelText("Search zones"), {
    target: { value: "Arnala" },
  });
  expect(screen.getByText("Arnala")).toBeTruthy();
  expect(screen.queryByText("Nirmal")).toBeNull();
  fireEvent.change(screen.getByLabelText("Search zones"), {
    target: { value: "not a zone" },
  });
  expect(screen.getByText("No zones match this selection.")).toBeTruthy();
});
it("maps a zone click and toggles layers", async () => {
  fixtures();
  const { container } = render(
    <MapView regions={fixture("vasai/regions")} onExpand={() => {}} />,
  );
  const path = container.querySelector("path.leaflet-interactive")!;
  expect(path).toBeTruthy();
  fireEvent.click(path);
  expect(await screen.findByText(/Z01 · SAMPLE ZONE/)).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Layers" }));
  fireEvent.click(screen.getByRole("checkbox", { name: "Susceptibility" }));
  expect(
    container
      .querySelector("path.leaflet-interactive")
      ?.getAttribute("fill-opacity"),
  ).toBe("0");
  fireEvent.error(container.querySelector('img[src*="vasai-virar"]')!);
  expect(screen.getByText(/Basemap unavailable/)).toBeTruthy();
});
it("shows chart and map empty states", () => {
  const { rerender } = render(
    <Distribution data={{ ...fixture("dashboard"), zones: 0 }} />,
  );
  expect(screen.getByText("No classified zones available.")).toBeTruthy();
  rerender(<MapView regions={[]} onExpand={() => {}} />);
  expect(screen.getByText("No study zones available.")).toBeTruthy();
});
it("handles service errors and retries", async () => {
  observe();
  vi.stubGlobal("fetch", async () => ({ ok: false }));
  render(<App />);
  expect(await screen.findByRole("alert")).toBeTruthy();
  fixtures();
  fireEvent.click(screen.getByRole("button", { name: "Retry" }));
  await screen.findByText("Zone distribution");
});
it("renders the empty historical archive and methodology", async () => {
  fixtures();
  window.location.hash = "events";
  render(<App />);
  await screen.findByText("Mumbai monsoon flood");
  fireEvent.change(screen.getByLabelText("Study area"), {
    target: { value: "vasai" },
  });
  await screen.findByText("No verified events in this dataset");
  fireEvent.click(screen.getByText("Explore data sources"));
  await screen.findByText("Offline topographic basemap");
});
it("requests the real API route in local mode", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValue({ ok: true, json: () => fixture("regions") });
  vi.stubGlobal("fetch", fetcher);
  const r = await get<any[]>("regions");
  expect(fetcher.mock.calls[0][0]).toBe("/api/regions");
  expect(r).toHaveLength(426);
});

it("shows georeferenced satellite imagery and regional factor layers", async () => {
  fixtures();
  const { container } = render(
    <MapView large regions={fixture("regions")} onExpand={() => {}} />,
  );
  expect(container.querySelector('img[src*="mmr.webp"]')).toBeTruthy();
  const layer = screen.getByLabelText("Map layer");
  fireEvent.change(layer, { target: { value: "optical" } });
  expect(
    container.querySelector('img[src*="thane-creek-optical.jpg"]'),
  ).toBeTruthy();
  expect(
    container.querySelector('img[src*="thane-creek-water.png"]'),
  ).toBeTruthy();
  fireEvent.click(screen.getByLabelText("Highlight water candidates"));
  expect(
    container.querySelector('img[src*="thane-creek-water.png"]'),
  ).toBeNull();
  fireEvent.change(layer, { target: { value: "radar" } });
  expect(container.querySelector('img[src*="thane-radar.png"]')).toBeTruthy();
  fireEvent.change(layer, { target: { value: "rainfall" } });
  expect(container.querySelector('img[src*="thane-radar.png"]')).toBeNull();
  fireEvent.change(screen.getByLabelText("Explore locality"), {
    target: { value: "Navi Mumbai" },
  });
  expect(screen.getByLabelText("Explore locality")).toHaveProperty(
    "value",
    "Navi Mumbai",
  );
});
