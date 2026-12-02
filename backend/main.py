"""FloodSight local API. Run from the project root with uvicorn backend.main:app."""

from contextlib import asynccontextmanager, closing
from pathlib import Path
import sqlite3, os, json
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from backend.geospatial.pipeline import load_zones
from backend.ml.model import score, CLASSES

ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv("FLOODSIGHT_DATA", ROOT / "data")).resolve()
DB = Path(os.getenv("FLOODSIGHT_DB", ROOT / "outputs" / "catalog.sqlite")).resolve()
Scope = Literal["mmr", "vasai"]
SOURCES = [
    {
        "name": "Demonstration analysis zones",
        "provider": "FloodSight",
        "kind": "Vector polygons",
        "coverage": "Vasai–Virar",
        "resolution": "18 illustrative zones",
        "period": "Version 1.0",
        "method": "Voronoi partitions clipped to a hand-drawn study envelope. Areas calculated in UTM zone 43N.",
        "limitation": "Illustrative zones and study boundary are not administrative boundaries.",
    },
    {
        "name": "Sample environmental indicators",
        "provider": "FloodSight",
        "kind": "Demonstration attributes",
        "coverage": "Study zones",
        "resolution": "One record per zone",
        "period": "Version 1.0",
        "method": "Assigned elevation, slope and distance-to-water values feed a transparent weighted score.",
        "limitation": "Sample inputs are not measured terrain or rainfall observations.",
    },
    {
        "name": "Offline topographic basemap",
        "provider": "OpenStreetMap · OpenFreeMap · OpenMapTiles · Mapzen Terrain",
        "kind": "Cartographic context",
        "coverage": "Mumbai Metropolitan Region and surroundings",
        "resolution": "Regional overview with higher detail near Vasai–Virar",
        "period": "OSM snapshot 22 Nov 2026 · terrain survey dates vary",
        "method": "Roads, waterways and land cover rendered with terrain relief for offline exploration.",
        "limitation": "Cartographic context only. Basemap pixels do not enter the susceptibility score.",
    },
]


class Region(BaseModel):
    id: str
    name: str
    elevation: float
    slope: float
    distance: float
    area: float
    score: float
    level: str
    population_density: float | None = None
    built_pct: float | None = None
    rainfall: float | None = None
    locality: str = "Vasai–Virar"
    geometry: dict


class Band(BaseModel):
    level: str
    area: float
    count: int


class Overview(BaseModel):
    area: float
    zones: int
    overall: str
    high_area: float
    high_percent: float
    events: int
    distribution: list[Band]
    demo: bool


class Source(BaseModel):
    url: str | None = None
    name: str
    provider: str
    kind: str
    coverage: str
    resolution: str
    period: str
    method: str
    limitation: str


class Event(BaseModel):
    id: str
    name: str
    location: str
    date: str
    source: str
    information: str


class Metrics(BaseModel):
    method: str
    trained: bool
    description: str
    weights: dict[str, int]


class Health(BaseModel):
    status: Literal["ok", "missing-data"]
    mode: str


def init_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB)) as con:
        con.executescript(
            "CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,name TEXT,location TEXT,date TEXT,source TEXT,information TEXT); CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT);"
        )
        con.execute(
            "INSERT OR REPLACE INTO metadata VALUES ('sources',?)",
            (json.dumps(SOURCES),),
        )
        event_file = DATA / "events.json"
        if event_file.is_file():
            for event in json.loads(event_file.read_text(encoding="utf-8")):
                con.execute(
                    "INSERT OR REPLACE INTO events VALUES (:id,:name,:location,:date,:source,:information)",
                    event,
                )
        con.commit()


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="FloodSight", version="2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


def rows(scope: Scope = "mmr"):
    path = DATA / ("mmr_zones.geojson" if scope == "mmr" else "zones.geojson")
    if not path.exists():
        return []
    try:
        frame = load_zones(path).to_crs(4326)
        result = []
        for feature in frame.iterfeatures():
            props = feature["properties"]
            value, level = score(
                *(props[k] for k in ["elevation", "slope", "distance"])
            )
            result.append(
                Region(**props, geometry=feature["geometry"], score=value, level=level)
            )
        return result
    except (ValueError, KeyError, RuntimeError) as exc:
        raise HTTPException(
            422, "Study dataset failed geometry or indicator validation."
        ) from exc


@app.get("/api/health", response_model=Health)
def health(scope: Scope = "mmr"):
    return {
        "status": "ok" if rows(scope) else "missing-data",
        "mode": "regional screening" if scope == "mmr" else "demonstration",
    }


@app.get("/api/regions", response_model=list[Region])
@app.get("/api/susceptibility", response_model=list[Region])
def regions(scope: Scope = "mmr"):
    return rows(scope)


@app.get("/api/regions/{region_id}", response_model=Region)
@app.get("/api/susceptibility/{region_id}", response_model=Region)
def region(region_id: str):
    for r in rows("vasai" if region_id.startswith("Z") else "mmr"):
        if r.id == region_id:
            return r
    raise HTTPException(404, "Unknown study zone.")


@app.get("/api/flood-events", response_model=list[Event])
def events(scope: Scope = "mmr"):
    with closing(sqlite3.connect(DB)) as con:
        con.row_factory = sqlite3.Row
        return [
            dict(row)
            for row in con.execute(
                "SELECT * FROM events WHERE ? = 'mmr' OR location LIKE '%Vasai%' OR location LIKE '%Virar%' ORDER BY date DESC",
                (scope,),
            )
        ]


@app.get("/api/flood-extent/{event_id}", response_model=dict)
def extent(event_id: str):
    if not any(e["id"] == event_id for e in events()):
        raise HTTPException(404, "Unknown event.")
    path = DATA / "extents" / (Path(event_id).name + ".geojson")
    if not path.is_file():
        raise HTTPException(404, "No verified extent available for this event.")
    return json.loads(path.read_text())


@app.get("/api/metrics", response_model=Metrics)
def metrics(scope: Scope = "mmr"):
    return dict(
        method="Weighted terrain score",
        trained=False,
        description=(
            "An experimental index on a 0–100 scale. Higher scores indicate lower, flatter terrain nearer mapped water. Rainfall and settlement layers provide separate context."
            if scope == "mmr"
            else "An experimental index calculated from assigned demonstration values."
        ),
        weights={"Elevation": 40, "Slope": 25, "Distance to water": 35},
    )


@app.get("/api/data-sources", response_model=list[Source])
def sources(scope: Scope = "mmr"):
    with closing(sqlite3.connect(DB)) as con:
        catalog = json.loads(
            con.execute("SELECT value FROM metadata WHERE key='sources'").fetchone()[0]
        )

    regional_file = DATA / "mmr_sources.json"
    if scope == "mmr" and regional_file.is_file():
        return json.loads(regional_file.read_text(encoding="utf-8")) + [catalog[-1]]
    return catalog if scope == "vasai" else [catalog[-1]]


@app.get("/api/dashboard", response_model=Overview)
def dashboard(scope: Scope = "mmr"):
    data = rows(scope)
    area = sum(r.area for r in data)
    high = sum(r.area for r in data if r.level in CLASSES[3:])
    dist = [
        dict(
            level=c,
            area=sum(r.area for r in data if r.level == c),
            count=sum(r.level == c for r in data),
        )
        for c in CLASSES
    ]
    overall = (
        CLASSES[min(4, int(sum(r.score * r.area for r in data) / area // 20))]
        if area
        else "Unavailable"
    )
    return dict(
        area=area,
        zones=len(data),
        overall=overall,
        high_area=high,
        high_percent=100 * high / area if area else 0,
        events=len(events(scope)),
        distribution=dist,
        demo=(scope == "vasai"),
    )


# The default production frontend uses relative API paths on this same origin.
from fastapi.staticfiles import StaticFiles

build = ROOT.parent / "dist"
if (build / "index.html").is_file():
    app.mount("/", StaticFiles(directory=build, html=True), name="frontend")
