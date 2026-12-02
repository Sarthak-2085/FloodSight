import { useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import {
  Layers,
  Plus,
  Minus,
  LocateFixed,
  Maximize2,
  Map as MapIcon,
  X,
  Navigation2,
} from "lucide-react";
import { colors, fmt, type Region } from "./api";
const THEMES = {
  rainfall: {
    label: "Monsoon rainfall · 2024",
    unit: "mm",
    breaks: [3000, 3500, 4000, 5000],
    colors: ["#e0ebbd", "#adcfa7", "#6eb29e", "#4991a2", "#32658d"],
    labels: [
      "<3,000 mm",
      "3,000–3,500",
      "3,500–4,000",
      "4,000–5,000",
      "≥5,000 mm",
    ],
  },
  population_density: {
    label: "Population density · 2020",
    unit: "people/km²",
    breaks: [200, 1000, 5000, 15000],
    colors: ["#ece6bf", "#d6c39e", "#bd9781", "#a27276", "#784a6b"],
    labels: [
      "<200",
      "200–1,000",
      "1,000–5,000",
      "5,000–15,000",
      "≥15,000 people/km²",
    ],
  },
  built_pct: {
    label: "Built-up share · 2020",
    unit: "%",
    breaks: [2, 10, 25, 50],
    colors: ["#e4ead0", "#c5c6ae", "#a3a18e", "#927e76", "#6c565c"],
    labels: ["<2%", "2–10%", "10–25%", "25–50%", "≥50%"],
  },
  level: {
    label: "Susceptibility",
    unit: "",
    breaks: [] as number[],
    colors: Object.values(colors),
    labels: Object.keys(colors),
  },
  elevation: {
    label: "Elevation",
    unit: "m",
    breaks: [10, 30, 80, 150],
    colors: ["#c3dcc6", "#a2c3a6", "#87a17b", "#a09068", "#796b54"],
    labels: ["<10 m", "10–30 m", "30–80 m", "80–150 m", "≥150 m"],
  },
  slope: {
    label: "Slope",
    unit: "°",
    breaks: [2, 5, 10, 20],
    colors: ["#dce9b9", "#c2d39b", "#9fab70", "#827c59", "#65583e"],
    labels: ["<2°", "2–5°", "5–10°", "10–20°", "≥20°"],
  },
  distance: {
    label: "Distance to water",
    unit: "m",
    breaks: [250, 750, 1500, 2500],
    colors: ["#3b8496", "#73a7ad", "#a8c8bc", "#cdd8b5", "#e3e3c9"],
    labels: ["<250 m", "250–750 m", "750–1,500 m", "1.5–2.5 km", "≥2.5 km"],
  },
};
type Theme = keyof typeof THEMES;
const opticalBounds: L.LatLngBoundsExpression = [
  [19.01, 72.94],
  [19.19, 73.04],
];
export function MapView({
  regions,
  large = false,
  onExpand,
}: {
  regions: Region[];
  large?: boolean;
  onExpand: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null),
    map = useRef<L.Map | null>(null),
    group = useRef<L.LayerGroup | null>(null);
  const [layers, setLayers] = useState(false),
    [show, setShow] = useState(true),
    [bound, setBound] = useState(true),
    [base, setBase] = useState(true),
    [selected, pick] = useState<Region | null>(null),
    [err, setErr] = useState(false),
    [sim, setSim] = useState(false);
  const local = regions[0]?.id.startsWith("Z");
  const [theme, setTheme] = useState<Theme>("level"),
    [scene, setScene] = useState<"" | "optical" | "radar">(() =>
      large && !local && location.hash.endsWith("?scene=optical")
        ? "optical"
        : "",
    ),
    [locality, setLocality] = useState("");
  const optical = Boolean(scene);
  const [waterMask, setWaterMask] = useState(true);
  const legend = THEMES[theme];
  const backdrop = useRef<L.LayerGroup | null>(null);
  function reset() {
    if (!map.current || !regions.length) return;
    const b = L.geoJSON(regions.map((r) => r.geometry)).getBounds();
    map.current.fitBounds(b, { padding: [30, 18], animate: false });
  }
  useEffect(() => {
    if (!ref.current || !regions.length) return;
    const m = L.map(ref.current, {
      zoomControl: false,
      attributionControl: false,
      scrollWheelZoom: large,
      zoomSnap: 0.05,
      minZoom: 7,
      maxZoom: 15,
      maxBounds: [
        [18.35, 71.85],
        [20.0, 74.1],
      ],
      maxBoundsViscosity: 0.9,
    });
    map.current = m;
    backdrop.current = L.layerGroup([
      L.imageOverlay("/cartography/maharashtra.webp", [
        [16.9, 68.4],
        [21.4, 77.8],
      ]),
      L.imageOverlay("/cartography/mmr.webp", [
        [18.35, 71.85],
        [20.0, 74.1],
      ]).on("error", () => setErr(true)),
      ...(local
        ? [
            L.imageOverlay("/cartography/region.webp", [
              [18.78, 71.84],
              [20.08, 73.88],
            ]),
            L.imageOverlay("/cartography/vasai-virar.webp", [
              [19.18, 72.58],
              [19.66, 73.12],
            ]).on("error", () => setErr(true)),
          ]
        : []),
    ]).addTo(m);
    group.current = L.layerGroup().addTo(m);
    const labels: [string, number, number, string][] = [
      ...(local
        ? ([
            ["VIRAR", 19.463, 72.815, "town"],
            ["VASAI", 19.347, 72.811, "town"],
            ["Arabian Sea", 19.39, 72.7, "sea"],
          ] as [string, number, number, string][])
        : []),
    ];
    labels.forEach(([name, lat, lng, cls]) =>
      L.marker([lat, lng], {
        interactive: false,
        keyboard: false,
        icon: L.divIcon({
          className: "geo-label " + cls,
          html: name,
          iconSize: [100, 16],
          iconAnchor: [50, 8],
        }),
      }).addTo(m),
    );
    reset();
    const observer = new ResizeObserver(() => {
      m.invalidateSize();
    });
    observer.observe(ref.current);
    return () => {
      observer.disconnect();
      m.remove();
      map.current = null;
    };
  }, [regions, large]);
  useEffect(() => {
    const m = map.current,
      g = group.current;
    if (!m || !g) return;
    g.clearLayers();
    for (const r of regions) {
      if (optical) continue;
      const value = theme === "level" ? null : r[theme];
      const idx =
        value == null
          ? 0
          : legend.breaks.filter((limit) => value >= limit).length;
      const fill =
        theme === "level"
          ? colors[r.level]
          : value == null
            ? "#d8dad5"
            : legend.colors[idx];
      const layer = L.geoJSON(r.geometry, {
        style: {
          color: selected?.id === r.id ? "#264a3d" : "#7f8067",
          weight:
            selected?.id === r.id
              ? 2.8
              : bound && !optical
                ? local
                  ? 1
                  : 0.6
                : 0,
          fillColor: fill,
          fillOpacity: show && !optical ? 0.62 : 0,
          opacity: 0.82,
        },
      }).addTo(g);
      layer.on("click", () => pick(r));
      layer.bindTooltip(
        r.name +
          " · " +
          (theme === "level"
            ? r.level
            : value == null
              ? "No data"
              : fmt(value) + " " + legend.unit),
        { sticky: true },
      );
    }
    if (sim)
      L.polygon(
        [
          [19.369, 72.799],
          [19.374, 72.802],
          [19.371, 72.807],
          [19.366, 72.809],
          [19.363, 72.805],
          [19.365, 72.801],
        ],
        { color: "#317f94", weight: 2, dashArray: "4 3", fillOpacity: 0.5 },
      )
        .bindTooltip("Simulated water extent · illustrative only")
        .addTo(g);
  }, [regions, show, bound, selected, large, sim, theme, optical]);
  useEffect(() => {
    const m = map.current;
    if (!m || !optical) return;
    const photo = L.imageOverlay(
      scene === "radar"
        ? "/satellite/thane-radar.png"
        : "/satellite/thane-creek-optical.jpg",
      opticalBounds,
      { zIndex: 2 },
    )
      .on("error", () => setErr(true))
      .addTo(m);
    m.fitBounds(opticalBounds, { padding: [24, 12], animate: false });
    return () => {
      photo.remove();
    };
  }, [scene, regions, large]);
  useEffect(() => {
    if (!map.current || scene !== "optical" || !waterMask) return;
    const mask = L.imageOverlay(
      "/satellite/thane-creek-water.png",
      opticalBounds,
      { opacity: 0.7, zIndex: 3 },
    )
      .on("error", () => setErr(true))
      .addTo(map.current);
    return () => {
      mask.remove();
    };
  }, [waterMask, scene, regions, large]);
  useEffect(() => {
    const m = map.current,
      b = backdrop.current;
    if (m && b) {
      if (base) b.addTo(m);
      else b.remove();
    }
  }, [base, large, regions]);
  return (
    <section className={"panel map-panel " + (large ? "big" : "")}>
      <div className="panel-head">
        <div>
          <h2>
            <MapIcon />
            Susceptibility map
          </h2>
          <p>
            {local
              ? "Illustrative zones in Vasai–Virar"
              : "4 km analysis grid · Published MMR research footprint"}
          </p>
        </div>
        {!large && (
          <button
            className="square"
            aria-label="Open full map"
            onClick={onExpand}
          >
            <Maximize2 size={16} />
          </button>
        )}
      </div>
      {large && (
        <div className="factor-controls">
          <label>
            Map layer{" "}
            <select
              aria-label="Map layer"
              value={scene || theme}
              onChange={(e) => {
                const value = e.target.value;
                setScene(value === "optical" || value === "radar" ? value : "");
                pick(null);
                setLocality("");
                if (value !== "optical" && value !== "radar") {
                  setTheme(value as Theme);
                  if (optical) reset();
                  setShow(true);
                }
              }}
            >
              {Object.entries(THEMES)
                .filter(
                  ([k]) =>
                    !local ||
                    ["level", "slope", "elevation", "distance"].includes(k),
                )
                .sort(([a], [b]) =>
                  a === "level" ? -1 : b === "level" ? 1 : 0,
                )
                .map(([k, v]) => (
                  <option value={k} key={k}>
                    {v.label}
                  </option>
                ))}
              {!local && (
                <>
                  <option value="optical">
                    Sentinel-2 optical · Thane Creek
                  </option>
                  <option value="radar">Sentinel-1 radar · Thane Creek</option>
                </>
              )}
            </select>
          </label>
          {scene === "optical" && (
            <label>
              <input
                type="checkbox"
                checked={waterMask}
                onChange={(e) => setWaterMask(e.target.checked)}
              />{" "}
              Highlight water candidates
            </label>
          )}
          {!local && !optical && (
            <label>
              Explore locality{" "}
              <select
                className="locality-picker"
                aria-label="Explore locality"
                value={locality}
                onChange={(e) => {
                  setLocality(e.target.value);
                  setScene("");
                  pick(null);
                  const group = regions.filter(
                    (r) => r.locality === e.target.value,
                  );
                  if (!group.length) reset();
                  else
                    map.current?.fitBounds(
                      L.geoJSON(group.map((r) => r.geometry)).getBounds(),
                      { padding: [25, 25], maxZoom: 12 },
                    );
                }}
              >
                <option value="">Entire study</option>
                {Array.from(new Set(regions.map((r) => r.locality)))
                  .sort()
                  .map((k) => (
                    <option key={k}>{k}</option>
                  ))}
              </select>
            </label>
          )}
        </div>
      )}
      <div className="map-stage">
        {regions.length ? (
          <>
            <div
              ref={ref}
              className="map-canvas"
              aria-label={
                local
                  ? "Interactive Vasai–Virar susceptibility map"
                  : "Interactive Mumbai Metropolitan Region susceptibility map"
              }
            />
            <div className="north">
              <Navigation2 size={17} fill="currentColor" />N
            </div>
            {!optical && (
              <div className="map-actions">
                <button
                  onClick={() => setLayers(!layers)}
                  aria-expanded={layers}
                >
                  <Layers size={16} />
                  Layers
                </button>
                {layers && (
                  <div className="layer-options">
                    {[
                      [
                        theme === "level" ? "Susceptibility" : legend.label,
                        show,
                        setShow,
                      ],
                      ["Zone outlines", bound, setBound],
                      ["Basemap", base, setBase],
                      ...(local ? [["Simulated extent", sim, setSim]] : []),
                    ].map(([label, state, set]) => (
                      <label key={String(label)}>
                        <input
                          type="checkbox"
                          checked={Boolean(state)}
                          onChange={(e) =>
                            (set as (v: boolean) => void)(e.target.checked)
                          }
                        />
                        {String(label)}
                      </label>
                    ))}
                  </div>
                )}
              </div>
            )}
            <div className="zoom">
              <button
                aria-label="Zoom in"
                onClick={() => map.current?.zoomIn(0.5)}
              >
                <Plus />
              </button>
              <button
                aria-label="Zoom out"
                onClick={() => map.current?.zoomOut(0.5)}
              >
                <Minus />
              </button>
              <button
                aria-label="Fit study area"
                onClick={() => {
                  setScene("");
                  setLocality("");
                  pick(null);
                  reset();
                }}
              >
                <LocateFixed />
              </button>
            </div>
            {selected && (
              <div className="map-info">
                <button
                  className="close"
                  aria-label="Close zone details"
                  onClick={() => pick(null)}
                >
                  <X size={14} />
                </button>
                <small>
                  {selected.id} · {local ? "SAMPLE ZONE" : "ANALYSIS ZONE"}
                </small>
                <strong>{selected.name}</strong>
                <span>
                  {selected.level} · {fmt(selected.area)} km² · Score{" "}
                  {selected.score}
                </span>
                <p>
                  {fmt(selected.elevation)} m elevation · {fmt(selected.slope)}°
                  slope · {fmt(selected.distance)} m to mapped water
                </p>
                {!local && (
                  <p>
                    {selected.rainfall == null
                      ? "Rainfall unavailable"
                      : fmt(selected.rainfall) + " mm monsoon rain (2024)"}{" "}
                    ·{" "}
                    {selected.population_density == null
                      ? "Density unavailable"
                      : fmt(selected.population_density) + " people/km² (2020)"}
                  </p>
                )}
              </div>
            )}
            {sim && (
              <div className="simulation-note">
                Simulated water extent · illustrative only
              </div>
            )}
            {err && (
              <div className="map-error">
                Basemap unavailable · Zone overlay available
              </div>
            )}
            <div className="attribution">
              {optical &&
                "Contains modified Copernicus Sentinel data (2025) · "}
              ©{" "}
              <a href="https://www.openstreetmap.org/copyright">
                OpenStreetMap
              </a>{" "}
              ·{" "}
              <a href="https://openfreemap.org/">OpenFreeMap / OpenMapTiles</a>{" "}
              ·{" "}
              <a href="https://registry.opendata.aws/terrain-tiles/">
                Mapzen Terrain
              </a>
            </div>
          </>
        ) : (
          <div className="empty">No study zones available.</div>
        )}
      </div>
      {large && !optical && regions.length > 0 && (
        <label className="zone-picker">
          Explore a zone{" "}
          <select
            value={selected?.id || ""}
            onChange={(e) => {
              const r = regions.find((v) => v.id === e.target.value) || null;
              pick(r);
              if (r)
                map.current?.fitBounds(L.geoJSON(r.geometry).getBounds(), {
                  padding: [50, 50],
                  maxZoom: 14,
                });
              else reset();
            }}
          >
            <option value="">All study zones</option>
            {regions
              .filter((r) => !locality || r.locality === locality)
              .map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
          </select>
        </label>
      )}
      <div className="legend">
        <b>
          {scene === "radar"
            ? "Sentinel-1"
            : scene === "optical"
              ? "Sentinel-2"
              : legend.label}
        </b>
        {(scene === "radar"
          ? [
              ["Lower radar return", "#292929"],
              ["Higher radar return", "#ccc"],
            ]
          : scene === "optical"
            ? [
                [
                  waterMask
                    ? "Open-water candidate · 26 Jan 2025"
                    : "True colour · 26 Jan 2025",
                  waterMask ? "#168ca7" : "#7c926b",
                ],
              ]
            : legend.labels.map((v, i) => [v, legend.colors[i]])
        ).map(([k, v]) => (
          <span key={k}>
            <i style={{ background: v }} />
            {k}
          </span>
        ))}
      </div>
      {large && (
        <p className="map-footnote">
          {scene === "radar"
            ? "31 January 2025 · Terrain-corrected VV backscatter (−23 to +1 dB). Dark returns can indicate calm water or radar shadow. RTC by Catalyst via Microsoft Planetary Computer."
            : optical
              ? "26 January 2025 · Clear-sky optical sample of Thane Creek. Highlighted pixels can include tidal and permanent water. Transparent pixels include dry and excluded areas."
              : local
                ? "Illustrative local terrain values. Select a zone to inspect its score."
                : "Select a zone to inspect its terrain and water proximity. High scores flag terrain for further investigation. The index does not predict flood timing or depth."}
        </p>
      )}
    </section>
  );
}
