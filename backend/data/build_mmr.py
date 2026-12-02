"""Build regional screening cells from bundled geographical inputs in UTM zone 43N.

Run with python -m backend.data.build_mmr from the project root. Locality
names describe the nearest reference town. They are independent of ward limits.
"""

from pathlib import Path
import math
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.windows import from_bounds, Window
from shapely import STRtree, box, set_precision
from shapely.geometry import Point, MultiPolygon, Polygon
from shapely.ops import unary_union, transform as transform_geometry
from rasterio.mask import mask
from pyproj import Transformer
from backend.geospatial.pipeline import METRIC_CRS

DATA = Path(__file__).resolve().parent
CELL = 4000
# Representative town locations in WGS84 for meaningful regional map navigation.
PLACES = [
    ("South Mumbai", 72.833, 18.939),
    ("Dadar", 72.842, 19.018),
    ("Kurla", 72.881, 19.074),
    ("Andheri", 72.847, 19.119),
    ("Borivali", 72.860, 19.230),
    ("Mulund", 72.953, 19.173),
    ("Mira–Bhayandar", 72.852, 19.292),
    ("Vasai–Virar", 72.816, 19.408),
    ("Palghar", 72.768, 19.697),
    ("Boisar", 72.755, 19.804),
    ("Saphale", 72.821, 19.574),
    ("Thane", 72.978, 19.219),
    ("Bhiwandi", 73.062, 19.294),
    ("Kalyan", 73.132, 19.241),
    ("Dombivli", 73.087, 19.218),
    ("Ulhasnagar", 73.164, 19.216),
    ("Ambernath", 73.186, 19.189),
    ("Badlapur", 73.251, 19.166),
    ("Navi Mumbai", 73.011, 19.071),
    ("Panvel", 73.116, 18.990),
    ("Uran", 72.937, 18.877),
    ("Karjat", 73.315, 18.912),
    ("Khopoli", 73.345, 18.784),
    ("Matheran", 73.269, 18.987),
    ("Neral", 73.318, 19.026),
    ("Pen", 73.088, 18.736),
    ("Alibag", 72.874, 18.642),
    ("Shahapur", 73.332, 19.453),
    ("Titwala", 73.205, 19.293),
    ("Padgha", 73.180, 19.359),
]


def grid_cells(boundary):
    """Clip a fixed projected lattice, retaining polygonal pieces only."""
    xmin, ymin, xmax, ymax = boundary.bounds
    for x in range(math.floor(xmin / CELL) * CELL, math.ceil(xmax / CELL) * CELL, CELL):
        for y in range(
            math.floor(ymin / CELL) * CELL, math.ceil(ymax / CELL) * CELL, CELL
        ):
            result = box(x, y, x + CELL, y + CELL).intersection(boundary)
            if result.is_empty:
                continue
            if result.geom_type == "GeometryCollection":
                result = unary_union(
                    [g for g in result.geoms if isinstance(g, (Polygon, MultiPolygon))]
                )
            if result.geom_type in ("Polygon", "MultiPolygon") and result.area > 0:
                yield x, y, result


def make():
    places = gpd.GeoSeries(
        [Point(lon, lat) for _, lon, lat in PLACES], crs=4326
    ).to_crs(METRIC_CRS)
    names = STRtree(places.array)
    outline_file = DATA / "mmr_boundary.geojson"
    boundary = gpd.read_file(outline_file).to_crs(METRIC_CRS).geometry.union_all()
    water = gpd.read_file(DATA / "mmr_water.geojson").to_crs(METRIC_CRS)
    open_water = water[
        water.geom_type.isin(["Polygon", "MultiPolygon"])
    ].geometry.union_all()
    boundary = boundary.difference(open_water).simplify(30, preserve_topology=True)
    water_index = STRtree(water.geometry.array)
    records = []
    with rasterio.open(DATA / "mmr_terrain.tif") as src, WarpedVRT(
        src,
        crs=METRIC_CRS,
        dtype="float32",
        nodata=np.nan,
        resampling=Resampling.bilinear,
    ) as dem, rasterio.open(DATA / "mmr_exposure.tif") as exposure, rasterio.open(
        DATA / "mmr_rainfall.tif"
    ) as rain:
        to_exposure = Transformer.from_crs(
            METRIC_CRS, exposure.crs, always_xy=True
        ).transform
        to_rain = Transformer.from_crs(METRIC_CRS, rain.crs, always_xy=True).transform
        height = dem.read(1, masked=True).filled(np.nan)
        dy, dx = np.gradient(height, abs(dem.transform.e), abs(dem.transform.a))
        slope = np.degrees(np.arctan(np.hypot(dy, dx)))
        for x, y, geom in grid_cells(boundary):
            win = from_bounds(*geom.bounds, dem.transform)
            c0 = max(0, math.floor(win.col_off))
            r0 = max(0, math.floor(win.row_off))
            c1 = min(dem.width, math.ceil(win.col_off + win.width))
            r1 = min(dem.height, math.ceil(win.row_off + win.height))
            if c1 <= c0 or r1 <= r0:
                continue
            elev = height[r0:r1, c0:c1]
            grads = slope[r0:r1, c0:c1]
            valid = (
                geometry_mask(
                    [geom],
                    out_shape=elev.shape,
                    transform=dem.window_transform(Window(c0, r0, c1 - c0, r1 - r0)),
                    invert=True,
                )
                & np.isfinite(elev)
                & np.isfinite(grads)
            )
            if not valid.any():
                continue
            point = geom.representative_point()
            _, dist = water_index.query_nearest(point, return_distance=True)
            town = PLACES[names.nearest(point)][0]
            ident = f"M{x//CELL:03d}-{y//CELL:03d}"
            exposure_values, _ = mask(
                exposure,
                [transform_geometry(to_exposure, geom)],
                crop=True,
                filled=False,
            )
            density, built = [
                round(float(b.mean()), 1) if b.count() else None
                for b in exposure_values
            ]
            rain_value = next(rain.sample([to_rain(point.x, point.y)], masked=True))[0]
            rainfall = (
                round(float(rain_value), 1)
                if not np.ma.is_masked(rain_value) and rain_value >= 0
                else None
            )
            records.append(
                dict(
                    population_density=density,
                    built_pct=built,
                    rainfall=rainfall,
                    id=ident,
                    name=f"{town} · {ident[1:]}",
                    locality=town,
                    geometry=geom,
                    elevation=round(float(np.mean(elev[valid])), 1),
                    slope=round(float(np.mean(grads[valid])), 2),
                    distance=round(float(dist.min()), 1),
                )
            )
    if not records:
        raise ValueError("No cells with valid regional terrain samples")
    frame = gpd.GeoDataFrame(records, crs=METRIC_CRS).to_crs(4326)
    frame.geometry = set_precision(frame.geometry.buffer(0), grid_size=0.000001)
    frame.to_file(DATA / "mmr_zones.geojson", driver="GeoJSON")
    print(
        f"Exported {len(frame)} zones associated with {frame.locality.nunique()} regional reference places."
    )


if __name__ == "__main__":
    make()
