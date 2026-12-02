"""Export identical API responses for a static, offline-capable demonstration."""

from fastapi.testclient import TestClient
from backend.main import app, ROOT

out = ROOT.parent / "frontend" / "public" / "demo"
out.mkdir(parents=True, exist_ok=True)
with TestClient(app) as c:
    for scope in ("mmr", "vasai"):
        folder = out if scope == "mmr" else out / "vasai"
        folder.mkdir(exist_ok=True)
        for name in (
            "dashboard",
            "regions",
            "susceptibility",
            "flood-events",
            "metrics",
            "data-sources",
            "health",
        ):
            r = c.get("/api/" + name, params={"scope": scope})
            r.raise_for_status()
            (folder / (name + ".json")).write_bytes(r.content)
