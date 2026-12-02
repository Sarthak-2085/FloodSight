import type { Geometry } from "geojson";
export type Scope = "mmr" | "vasai";
export type Region = {
  locality: string;
  population_density: number | null;
  built_pct: number | null;
  rainfall: number | null;
  id: string;
  name: string;
  elevation: number;
  slope: number;
  distance: number;
  area: number;
  score: number;
  level: string;
  geometry: Geometry;
};
export type Band = { level: string; area: number; count: number };
export type Dashboard = {
  area: number;
  zones: number;
  overall: string;
  high_area: number;
  high_percent: number;
  events: number;
  distribution: Band[];
  demo: boolean;
};
export type Source = {
  url?: string;
  name: string;
  provider: string;
  kind: string;
  coverage: string;
  resolution: string;
  period: string;
  method: string;
  limitation: string;
};
export type EventRecord = {
  id: string;
  name: string;
  location: string;
  date: string;
  source: string;
  information: string;
};
export type Metrics = {
  method: string;
  trained: boolean;
  description: string;
  weights: Record<string, number>;
};
export const colors: Record<string, string> = {
  "Very low": "#80a78d",
  Low: "#b1c78b",
  Moderate: "#ebc25f",
  High: "#e79858",
  "Very high": "#d57262",
};
export const fmt = (value: number) =>
  value.toLocaleString("en-IN", { maximumFractionDigits: 1 });
export const snapshot = import.meta.env.VITE_STATIC_DEMO === "1";
export async function get<T>(
  name: string,
  signal?: AbortSignal,
  scope: Scope = "mmr",
): Promise<T> {
  const url = snapshot
    ? "/demo/" + (scope === "vasai" ? "vasai/" : "") + name + ".json"
    : "/api/" + name + (scope === "vasai" ? "?scope=vasai" : "");
  const res = await fetch(url, { signal });
  if (!res.ok)
    throw new Error(
      "Unable to load " + name + ". Check the data service and try again.",
    );
  return res.json();
}
export const load = async (signal?: AbortSignal, scope: Scope = "mmr") => {
  const [dash, regions, events, sources, metrics] = await Promise.all([
    get<Dashboard>("dashboard", signal, scope),
    get<Region[]>("regions", signal, scope),
    get<EventRecord[]>("flood-events", signal, scope),
    get<Source[]>("data-sources", signal, scope),
    get<Metrics>("metrics", signal, scope),
  ]);
  return { dash, regions, events, sources, metrics };
};
export type Data = Awaited<ReturnType<typeof load>>;
