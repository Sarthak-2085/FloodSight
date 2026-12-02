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
      minZoom: 10,
      maxZoom: 15,
      maxBounds: [
        [18.78, 71.84],
        [20.08, 73.88],
      ],
      maxBoundsViscosity: 0.9,
    });
    map.current = m;
    backdrop.current = L.layerGroup([
      L.imageOverlay("/cartography/region.webp", [
        [18.78, 71.84],
        [20.08, 73.88],
      ]),
      L.imageOverlay("/cartography/vasai-virar.webp", [
        [19.18, 72.58],
        [19.66, 73.12],
      ]).on("error", () => setErr(true)),
    ]).addTo(m);
    group.current = L.layerGroup().addTo(m);
    const labels: [string, number, number, string][] = [
      ["VIRAR", 19.463, 72.815, "town"],
      ["NALASOPARA", 19.412, 72.814, "town"],
      ["VASAI", 19.347, 72.811, "town"],
      ["Arnala", 19.466, 72.751, "place"],
      ["Tungareshwar", 19.408, 72.937, "park"],
      ["Arabian Sea", 19.39, 72.7, "sea"],
      ["Vasai Creek", 19.319, 72.837, "sea"],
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
      reset();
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
      const layer = L.geoJSON(r.geometry, {
        style: {
          color: selected?.id === r.id ? "#264a3d" : "#7f8067",
          weight: selected?.id === r.id ? 2.8 : bound ? 1 : 0,
          fillColor: colors[r.level],
          fillOpacity: show ? 0.54 : 0,
          opacity: 0.82,
        },
      }).addTo(g);
      layer.on("click", () => pick(r));
      layer.bindTooltip(r.name + " · " + r.level, { sticky: true });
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
  }, [regions, show, bound, selected, large, sim]);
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
          <p>Spatial distribution across the study area</p>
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
      <div className="map-stage">
        {regions.length ? (
          <>
            <div
              ref={ref}
              className="map-canvas"
              aria-label="Interactive Vasai–Virar susceptibility map"
            />
            <div className="north">
              <Navigation2 size={17} fill="currentColor" />N
            </div>
            <div className="map-actions">
              <button onClick={() => setLayers(!layers)} aria-expanded={layers}>
                <Layers size={16} />
                Layers
              </button>
              {layers && (
                <div className="layer-options">
                  {[
                    ["Susceptibility", show, setShow],
                    ["Zone outlines", bound, setBound],
                    ["Basemap", base, setBase],
                    ["Simulated extent", sim, setSim],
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
              <button aria-label="Fit study area" onClick={reset}>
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
                <small>{selected.id} · SAMPLE ZONE</small>
                <strong>{selected.name}</strong>
                <span>
                  {selected.level} · {fmt(selected.area)} km² · Score{" "}
                  {selected.score}
                </span>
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
      {large && regions.length > 0 && (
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
            {regions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </select>
        </label>
      )}
      <div className="legend">
        <b>Susceptibility</b>
        {Object.entries(colors).map(([k, v]) => (
          <span key={k}>
            <i style={{ background: v }} />
            {k}
          </span>
        ))}
      </div>
    </section>
  );
}
