import { useEffect, useState } from "react";
import {
  Waves,
  LayoutDashboard,
  Map as MapIcon,
  ChartNoAxesColumn,
  History,
  Database,
  MapPin,
  FlaskConical,
  Scan,
  Grid2X2,
  Activity,
  TriangleAlert,
  ChartPie,
  Mountain,
  ChevronDown,
  SlidersHorizontal,
  BookOpen,
  Search,
  Info,
  Check,
  CalendarDays,
  FileStack,
  Menu,
  X,
} from "lucide-react";
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer } from "recharts";
import {
  load,
  colors,
  fmt,
  snapshot,
  type Data,
  type Region,
  type Dashboard,
} from "./api";
import { MapView } from "./MapView";
const tabs = [
  ["overview", "Overview", LayoutDashboard],
  ["map", "Flood map", MapIcon],
  ["analysis", "Analysis", ChartNoAxesColumn],
  ["events", "Flood events", History],
  ["sources", "Data sources", Database],
] as const;
type Page = (typeof tabs)[number][0];
const headings = {
  overview: [
    "Regional overview",
    "Flood susceptibility across the Vasai–Virar study area.",
  ],
  map: [
    "Interactive flood map",
    "Explore study zones, terrain and relative flood susceptibility.",
  ],
  analysis: [
    "Susceptibility analysis",
    "Compare environmental indicators and susceptibility across study zones.",
  ],
  events: [
    "Historical flood events",
    "Explore documented flood events within the study area.",
  ],
  sources: [
    "Data sources & methodology",
    "Explore the datasets and methods behind the regional assessment.",
  ],
};
function currentPage(): Page {
  return (
    tabs.find((t) => t[0] === window.location.hash.slice(1))?.[0] || "overview"
  );
}
function StudyCard({ data }: { data: Dashboard }) {
  const cards = [
    {
      label: "Study area",
      icon: Scan,
      value: fmt(data.area),
      unit: "km²",
      note: "Total mapped coverage",
      tone: "forest",
    },
    {
      label: "Analysed zones",
      icon: Grid2X2,
      value: data.zones,
      unit: "zones",
      note: "Individual study regions",
      tone: "teal",
    },
    {
      label: "Overall susceptibility",
      icon: Activity,
      value: data.overall,
      unit: "",
      note: "Area-weighted classification",
      tone: "amber",
    },
    {
      label: "High susceptibility area",
      icon: TriangleAlert,
      value: fmt(data.high_area),
      unit: "km²",
      note: fmt(data.high_percent) + "% of total study area",
      tone: "rose",
    },
  ];
  return (
    <div className="stats">
      {cards.map(({ label, icon: Icon, value, unit, note, tone }) => (
        <article className={"stat " + tone} key={label}>
          <div className="stat-top">
            <span className="stat-icon">
              <Icon size={18} />
            </span>
            {label}
          </div>
          <div className={"stat-value " + (!unit ? "word" : "")}>
            {!unit && <i />}
            {value} <small>{unit}</small>
          </div>
          <div className="stat-note">{note}</div>
        </article>
      ))}
    </div>
  );
}
export function Distribution({ data }: { data: Dashboard }) {
  return (
    <section className="panel distribution">
      <div className="panel-head">
        <div>
          <h2>
            <ChartPie />
            Zone distribution
          </h2>
          <p>Study zones by susceptibility class</p>
        </div>
      </div>
      {data.zones ? (
        <>
          <div className="donut">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.distribution}
                  dataKey="count"
                  nameKey="level"
                  innerRadius="74%"
                  outerRadius="94%"
                  startAngle={90}
                  endAngle={-270}
                  stroke="#fff"
                  strokeWidth={3}
                  isAnimationActive={false}
                >
                  {data.distribution.map((b) => (
                    <Cell key={b.level} fill={colors[b.level]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v) => [v, "zones"]} />
              </PieChart>
            </ResponsiveContainer>
            <div className="donut-label">
              <strong>{data.zones}</strong>
              <span>Total zones</span>
            </div>
          </div>
          <div className="bands">
            {data.distribution.map((b) => (
              <div key={b.level}>
                <span>
                  <i style={{ background: colors[b.level] }} />
                  {b.level}
                </span>
                <b>{b.count} zones</b>
                <em>{Math.round((100 * b.count) / data.zones)}%</em>
              </div>
            ))}
          </div>
        </>
      ) : (
        <p className="empty">No classified zones available.</p>
      )}
    </section>
  );
}
function Indicators({ regions }: { regions: Region[] }) {
  const entries = [
    ["elevation", "Mean elevation", "m", Mountain],
    ["slope", "Mean slope", "°", Activity],
    ["distance", "Mean distance to water", "m", Waves],
  ] as const;
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>
            <Mountain />
            Environmental indicators
          </h2>
          <p>Average sample conditions across analysed zones</p>
        </div>
      </div>
      <div className="indicators">
        {entries.map(([k, label, unit, Icon]) => (
          <div key={k}>
            <Icon />
            <small>{label}</small>
            <strong>
              {regions.length
                ? fmt(
                    regions.reduce((sum, r) => sum + r[k], 0) / regions.length,
                  )
                : "—"}{" "}
              <em>{unit}</em>
            </strong>
          </div>
        ))}
      </div>
    </section>
  );
}
function Analysis({ data }: { data: Data }) {
  const [filter, setFilter] = useState("All classes"),
    [query, setQuery] = useState("");
  const list = data.regions
    .filter(
      (r) =>
        (filter === "All classes" || r.level === filter) &&
        r.name.toLowerCase().includes(query.toLowerCase()),
    )
    .sort((a, b) => b.score - a.score);
  return (
    <>
      <div className="analysis-grid">
        <section className="panel detail">
          <h2>
            <SlidersHorizontal />
            Scoring method
          </h2>
          <h3>{data.metrics.method}</h3>
          <p>{data.metrics.description}</p>
          <div className="weights">
            {Object.entries(data.metrics.weights).map(([k, v]) => (
              <div key={k}>
                <span>{k}</span>
                <progress value={v} max={100} />
                <b>{v}%</b>
              </div>
            ))}
          </div>
        </section>
        <Indicators regions={data.regions} />
      </div>
      <section className="panel detail">
        <h2>
          <Grid2X2 />
          Zone comparison
        </h2>
        <div className="filters">
          <label>
            <Search size={16} />
            <input
              aria-label="Search zones"
              placeholder="Search zones"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </label>
          <select
            aria-label="Filter susceptibility class"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            {["All classes", ...Object.keys(colors)].map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                {[
                  "Zone",
                  "Class",
                  "Score / 100",
                  "Elevation",
                  "Slope",
                  "Water distance",
                ].map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {list.map((r) => (
                <tr key={r.id}>
                  <td>
                    <strong>{r.name}</strong>
                    <small>{r.id}</small>
                  </td>
                  <td>
                    <span className="level">
                      <i style={{ background: colors[r.level] }} />
                      {r.level}
                    </span>
                  </td>
                  <td>{r.score}</td>
                  <td>{r.elevation} m</td>
                  <td>{r.slope}°</td>
                  <td>{fmt(r.distance)} m</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!list.length && (
            <p className="empty">No zones match this selection.</p>
          )}
        </div>
      </section>
    </>
  );
}
function Sources({ data }: { data: Data }) {
  return (
    <>
      <div className="source-grid">
        {data.sources.map((s) => (
          <article className="panel detail" key={s.name}>
            <div className="source-icon">
              <Database />
            </div>
            <small className="cap">{s.kind}</small>
            <h3>{s.name}</h3>
            <p>{s.provider}</p>
            <dl>
              {[
                ["Coverage", s.coverage],
                ["Resolution", s.resolution],
                ["Period", s.period],
              ].map(([key, val]) => (
                <div key={key}>
                  <dt>{key}</dt>
                  <dd>{val}</dd>
                </div>
              ))}
            </dl>
            <p>{s.method}</p>
            <small>{s.limitation}</small>
          </article>
        ))}
      </div>
      <section className="panel detail">
        <h2>
          <BookOpen />
          Methodology
        </h2>
        <p>
          Each sample input is divided by its reference maximum (80 m elevation,
          12° slope, 2,500 m distance) and clipped to 0–1. The score combines
          the inverted values using weights of 40%, 25% and 35%. Lower terrain,
          gentler slopes and closer water receive higher scores.
        </p>
        <p>
          Five equal score intervals begin at 0, 20, 40, 60 and 80. The regional
          classification uses the area-weighted mean score. Susceptibility
          describes relative terrain conditions. It does not forecast flood
          timing or depth.
        </p>
        <p>
          Verified labels and compatible SAR scenes have not been integrated.
          Random Forest training and SAR change detection are available in the
          Python project for suitable inputs.
        </p>
      </section>
    </>
  );
}
export default function App() {
  const [page, setPage] = useState<Page>(currentPage),
    [data, setData] = useState<Data | null>(null),
    [error, setError] = useState(""),
    [retry, setRetry] = useState(0),
    [menu, setMenu] = useState(false),
    [about, setAbout] = useState(false);
  useEffect(() => {
    const f = () => {
      setPage(currentPage());
      setMenu(false);
      setAbout(false);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    load(controller.signal)
      .then(setData)
      .catch((e) => {
        if (!controller.signal.aborted) setError(e.message);
      });
    return () => controller.abort();
  }, [retry]);
  const go = (p: Page) => {
    window.location.hash = p;
  };
  return (
    <>
      <header>
        <div className="nav-wrap">
          <a className="brand" href="#overview">
            <span>
              <Waves size={28} />
            </span>
            FloodSight
          </a>
          <nav className={menu ? "open" : ""}>
            {tabs.map(([id, label, Icon]) => (
              <a
                key={id}
                href={"#" + id}
                className={page === id ? "active" : ""}
                aria-current={page === id ? "page" : undefined}
              >
                <Icon size={16} />
                {label}
              </a>
            ))}
          </nav>
          <div className="mode-wrap">
            <button
              className="mode"
              onClick={() => setAbout(!about)}
              aria-expanded={about}
            >
              <i />
              Demo mode
              <ChevronDown size={13} />
            </button>
            {about && (
              <div className="mode-info">
                <strong>Demonstration dataset</strong>
                <p>
                  Sample zone indicators and a rule-based susceptibility score.
                </p>
                <a href="#sources" onClick={() => setAbout(false)}>
                  View methodology
                </a>
              </div>
            )}
          </div>
          <button
            className="mobile-menu"
            aria-label="Toggle navigation"
            onClick={() => setMenu(!menu)}
          >
            {menu ? <X /> : <Menu />}
          </button>
        </div>
      </header>
      <main>
        <div className="page-heading">
          <div>
            <div className="eyebrow">
              <span /> VASAI–VIRAR STUDY AREA
            </div>
            <h1>{headings[page][0]}</h1>
            <p>{headings[page][1]}</p>
          </div>
          <div className="location">
            <MapPin size={17} />
            <div>
              <strong>Vasai–Virar</strong>
              <small>Maharashtra, India</small>
            </div>
          </div>
        </div>
        {error ? (
          <section className="panel empty" role="alert">
            <Info />
            <h2>Unable to load study data</h2>
            <p>{error}</p>
            <button className="pill" onClick={() => setRetry(retry + 1)}>
              Retry
            </button>
          </section>
        ) : !data ? (
          <div role="status" className="panel empty">
            Loading study data…
          </div>
        ) : (
          <>
            {page === "overview" && (
              <>
                <StudyCard data={data.dash} />
                <div className="overview-grid">
                  <MapView regions={data.regions} onExpand={() => go("map")} />
                  <Distribution data={data.dash} />
                </div>
                <div className="overview-grid lower">
                  <Indicators regions={data.regions} />
                  <section className="panel detail">
                    <h2>
                      <FileStack />
                      Dataset status
                    </h2>
                    <div className="statusline">
                      <span>
                        <Check /> Sample zones loaded
                      </span>
                      <b>{data.regions.length}</b>
                    </div>
                    <div className="statusline">
                      <span>
                        <CalendarDays /> Verified flood events
                      </span>
                      <a href="#events">{data.events.length} records</a>
                    </div>
                  </section>
                </div>
              </>
            )}
            {page === "map" && (
              <MapView large regions={data.regions} onExpand={() => {}} />
            )}
            {page === "analysis" && <Analysis data={data} />}
            {page === "events" && (
              <section className="panel">
                <div className="panel-head">
                  <div>
                    <h2>
                      <History />
                      Event archive
                    </h2>
                    <p>Source-backed records for Vasai–Virar</p>
                  </div>
                  <span className="pill">{data.events.length} records</span>
                </div>
                {data.events.length ? (
                  data.events.map((e) => (
                    <article className="detail" key={e.id}>
                      <h3>{e.name}</h3>
                      <p>
                        {e.date} · {e.location}
                      </p>
                      <p>{e.information}</p>
                      <p>Source · {e.source}</p>
                    </article>
                  ))
                ) : (
                  <div className="empty">
                    <div className="empty-icon">
                      <CalendarDays />
                    </div>
                    <h3>No verified events in this dataset</h3>
                    <p>
                      The archive needs dated, locally attributable flood
                      records before events or observed extents can be
                      displayed.
                    </p>
                    <a className="pill" href="#sources">
                      Explore data sources
                    </a>
                  </div>
                )}
              </section>
            )}
            {page === "sources" && <Sources data={data} />}
          </>
        )}
        <footer>
          <span>
            <FlaskConical size={15} /> Academic demonstration · Sample
            susceptibility data
          </span>
          <span>
            {snapshot ? "Offline dataset snapshot" : "Local data service"}
          </span>
        </footer>
      </main>
    </>
  );
}
