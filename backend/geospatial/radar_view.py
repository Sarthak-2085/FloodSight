"""Rebuild the bundled dated Thane Creek Sentinel-1 backscatter view.

Run python -m backend.geospatial.radar_view from the repository root.
A spatial subset is requested from the public Microsoft Planetary Computer
raster API, so rebuilding does not require downloading the full 1.8 GB scene.
"""

import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import rasterio
from rasterio.enums import ColorInterp
from rasterio.io import MemoryFile
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject, transform_bounds

ITEM = "S1A_IW_GRDH_1SDV_20250131T010323_20250131T010348_057681_071BF1_rtc"
CATALOG = (
    "https://planetarycomputer.microsoft.com/api/stac/v1/collections/sentinel-1-rtc"
)
BBOX = (72.94, 19.01, 73.04, 19.19)
WIDTH, HEIGHT = 512, 972
DISPLAY_DB = (-23, 1)
DESTINATION = Path(__file__).resolve().parents[2] / "frontend" / "public" / "satellite"


def build(output=DESTINATION):
    item_url = f"{CATALOG}/items/{ITEM}"
    with urlopen(item_url, timeout=45) as response:
        scene = json.load(response)
    params = urlencode({"collection": "sentinel-1-rtc", "item": ITEM, "assets": "vv"})
    box = ",".join(map(str, BBOX))
    crop_url = (
        f"https://planetarycomputer.microsoft.com/api/data/v1/item/bbox/"
        f"{box}/{WIDTH}x{HEIGHT}.tif?{params}"
    )
    with urlopen(crop_url, timeout=90) as response:
        payload = response.read()
    projected_bounds = transform_bounds("EPSG:4326", "EPSG:3857", *BBOX)
    dst_transform = from_bounds(*projected_bounds, WIDTH, HEIGHT)
    samples = np.full((HEIGHT, WIDTH), np.nan, dtype=np.float32)
    with MemoryFile(payload) as buffer, buffer.open() as src:
        if src.crs is None or src.count < 1:
            raise ValueError("Expected a georeferenced VV intensity band.")
        src_bounds = transform_bounds(src.crs, "EPSG:4326", *src.bounds)
        if not np.allclose(src_bounds, BBOX, rtol=0, atol=0.0001):
            raise ValueError("Remote crop bounds differ from the requested footprint.")
        source = src.read(1, masked=True).filled(np.nan)
        if src.count == 2:
            source[src.read(2) == 0] = np.nan
        source[(source <= 0) | ~np.isfinite(source)] = np.nan
        reproject(
            source,
            samples,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=dst_transform,
            dst_crs="EPSG:3857",
            src_nodata=np.nan,
            dst_nodata=np.nan,
            resampling=Resampling.nearest,
        )
    valid = np.isfinite(samples)
    if not valid.any():
        raise ValueError("No valid calibrated observations in this window.")
    db = 10 * np.log10(samples[valid])
    gray = np.zeros(samples.shape, dtype="uint8")
    lo, hi = DISPLAY_DB
    gray[valid] = np.rint(255 * np.clip((db - lo) / (hi - lo), 0, 1)).astype("uint8")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    # Store georeferencing in the JSON consumed by Leaflet; PNG holds a display image.
    with rasterio.Env(GDAL_PAM_ENABLED="NO"):
        with rasterio.open(
            output / "thane-radar.png",
            "w",
            driver="PNG",
            width=WIDTH,
            height=HEIGHT,
            count=2,
            dtype="uint8",
        ) as dst:
            dst.colorinterp = (ColorInterp.gray, ColorInterp.alpha)
            dst.write(gray, 1)
            dst.write(valid.astype("uint8") * 255, 2)
    meta = {
        "title": "Thane Creek radar backscatter",
        "image": "/satellite/thane-radar.png",
        "bounds": [[BBOX[1], BBOX[0]], [BBOX[3], BBOX[2]]],
        "acquired_utc": scene["properties"]["datetime"],
        "scene_id": ITEM,
        "scene_url": item_url,
        "source_product": "Sentinel-1A radiometrically terrain-corrected gamma nought VV",
        "polarisation": "VV",
        "relative_orbit": scene["properties"]["sat:relative_orbit"],
        "orbit_direction": scene["properties"]["sat:orbit_state"],
        "source_pixel_spacing_m": scene["assets"]["vv"]["raster:bands"][0][
            "spatial_resolution"
        ],
        "display_size": [WIDTH, HEIGHT],
        "display_range_db": list(DISPLAY_DB),
        "valid_display_pixels": int(valid.sum()),
        "projection": "EPSG:3857",
        "source_crop_url": crop_url,
        "attribution": "Contains modified Copernicus Sentinel data (2025). RTC processing by Catalyst. Access via Microsoft Planetary Computer.",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "processing": "Cropped the calibrated linear VV gamma-nought band, masked invalid samples, projected to Web Mercator, converted valid intensity to dB (10 log10 I), and applied the fixed grayscale display stretch.",
        "interpretation": "Dark areas have weaker radar returns. Open water and radar shadow can both appear dark. This single acquisition depicts backscatter, without flood delineation.",
    }
    (output / "radar-source.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8"
    )
    return meta


if __name__ == "__main__":
    metadata = build()
    print(f"Rendered {metadata['valid_display_pixels']} valid pixels.")
