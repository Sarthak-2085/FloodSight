import math
import json
import numpy as np
import pandas as pd
import pytest
import rasterio
import geopandas as gpd
from rasterio.transform import from_origin
from shapely.geometry import box
from fastapi.testclient import TestClient
from backend import main
from backend.geospatial.pipeline import load_zones, terrain
from backend.geospatial.sar import detect
from backend.ml.model import score, train
import joblib


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB", tmp_path / "test.sqlite")
    with TestClient(main.app) as c:
        yield c


def test_dashboard(client):
    assert client.get("/api/health").json()["status"] == "ok"
    d = main.Overview.model_validate(client.get("/api/dashboard").json())
    regions = client.get("/api/regions").json()
    assert d.zones == len(regions) == 426 and not d.demo
    assert d.area == pytest.approx(sum(r["area"] for r in regions))
    assert d.high_area == pytest.approx(
        sum(r["area"] for r in regions if r["level"] in ("High", "Very high"))
    )
    assert sum(b.count for b in d.distribution) == d.zones
    for name in ["regions", "susceptibility"]:
        assert client.get("/api/" + name + "/" + regions[0]["id"]).json() == regions[0]
        assert client.get("/api/" + name + "/absent").status_code == 404
    assert len(client.get("/api/flood-events").json()) == d.events == 2
    assert client.get("/api/flood-events?scope=vasai").json() == []
    assert client.get("/api/flood-extent/absent").status_code == 404
    assert len(client.get("/api/data-sources").json()) >= 7
    assert not client.get("/api/metrics").json()["trained"]


def test_missing_inputs(client, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DATA", tmp_path)
    assert client.get("/api/health").json()["status"] == "missing-data"
    assert client.get("/api/dashboard").json()["overall"] == "Unavailable"
    assert client.get("/api/susceptibility").json() == []


@pytest.mark.parametrize(
    "inputs,expected",
    [
        ((0, 0, 0), (100, "Very high")),
        ((80, 12, 2500), (0, "Very low")),
        ((40, 6, 1250), (50, "Moderate")),
    ],
)
def test_score(inputs, expected):
    assert score(*inputs) == expected


@pytest.mark.parametrize(
    "values", [(float("nan"), 1, 500), (0, -1, 3), (3, 91, 4), (2, 1, -20)]
)
def test_invalid_scores(values):
    with pytest.raises(ValueError):
        score(*values)


def test_geometry_validation(tmp_path):
    from shapely.geometry import Point

    path = tmp_path / "point.geojson"
    gpd.GeoDataFrame(geometry=[Point(72.8, 19.4)], crs=4326).to_file(path)
    with pytest.raises(ValueError):
        load_zones(path)


def write_raster(path, array, x=275000):
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=array.shape[1],
        height=array.shape[0],
        count=1,
        dtype="float32",
        crs="EPSG:32643",
        transform=from_origin(x, 2150000, 10, 10),
        nodata=-9999,
    ) as dst:
        dst.write(array.astype("float32"), 1)


def test_terrain_and_sar(tmp_path):
    path = tmp_path / "dem.tif"
    write_raster(path, np.tile(np.arange(10) * 10, (10, 1)))
    geom = gpd.GeoDataFrame(geometry=[box(275000, 2149900, 275100, 2150000)], crs=32643)
    terrain(geom, path, tmp_path / "terrain.geojson")
    zone = load_zones(tmp_path / "terrain.geojson").iloc[0]
    assert zone.slope == pytest.approx(45)
    assert zone.area == pytest.approx(0.01)
    first, second, out = (
        tmp_path / "a.tif",
        tmp_path / "b.tif",
        tmp_path / "water.geojson",
    )
    write_raster(first, np.full((6, 6), -10))
    a = np.full((6, 6), -10)
    a[1:4, 1:4] = -20
    write_raster(second, a)
    detect(first, second, out)
    assert len(json.loads(out.read_text())["features"]) == 1
    mask = tmp_path / "permanent.tif"
    write_raster(mask, np.ones((6, 6)))
    detect(first, second, out, mask)
    assert json.loads(out.read_text())["features"] == []
    write_raster(second, a, x=230000)
    with pytest.raises(ValueError):
        detect(first, second, out)


def test_experimental_forest_roundtrip(tmp_path):
    # Unit-test fixtures only. Never publish these labels or metrics as scientific evidence.
    frame = pd.DataFrame(
        [
            dict(elevation=e, slope=s, distance=d, label=c, spatial_block=b)
            for b in range(5)
            for e, s, d, c in [(5, 1, 80, "High"), (60, 8, 1900, "Low")]
        ]
    )
    frame.loc[0, "elevation"] = np.nan
    path = tmp_path / "model.joblib"
    metrics = train(frame, path)
    saved = joblib.load(path)
    assert (
        metrics["holdout_rows"] > 0
        and len(saved["model"].predict(frame[saved["features"]])) == 10
    )
    assert set(metrics["feature_importance"]) == set(saved["features"])
    with pytest.raises(ValueError):
        train(frame.drop(columns="label"), path)


def test_metro_and_local_are_separate(client):
    local = client.get("/api/dashboard?scope=vasai").json()
    assert local["zones"] == 18 and local["demo"]
    assert 216 < local["area"] < 217
    rs = client.get("/api/regions").json()
    assert {
        "Thane",
        "South Mumbai",
        "Navi Mumbai",
        "Alibag",
        "Karjat",
        "Vasai–Virar",
    } <= {z["locality"] for z in rs}
    assert all(z["rainfall"] is None or z["rainfall"] >= 0 for z in rs)
    assert all(z["built_pct"] is None or 0 <= z["built_pct"] <= 100 for z in rs)
    assert client.get("/api/regions/Z01").json()["name"] == "Arnala"
    assert client.get("/api/regions?scope=other").status_code == 422


def test_optical_water_requires_clear_valid_pixels():
    from backend.geospatial.optical import classify

    valid, water = classify(
        np.array([0.5, 0.5, 0.1, 0]),
        np.array([0.1, 0.1, 0.5, 0]),
        np.array([6, 9, 4, 6]),
    )
    assert water.tolist() == [True, False, False, False]
    assert valid.tolist() == [True, False, True, False]
