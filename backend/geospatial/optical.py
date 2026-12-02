"""Rebuild the bundled Sentinel-2 Thane Creek extract using public COG range reads.

Run from the project root: python -m backend.geospatial.optical
The published images use Web Mercator for direct display in Leaflet.
"""

from pathlib import Path
import json
import math
from urllib.request import urlopen

import numpy as np
import rasterio
from rasterio.enums import ColorInterp, Resampling
from rasterio.transform import from_bounds
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform_bounds

ITEM = "S2B_43QBB_20250126_0_L2A"
SOURCE = (
    f"https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/{ITEM}"
)
BOUNDS = (72.94, 19.01, 73.04, 19.19)
OUT = Path(__file__).resolve().parents[2] / "frontend/public/satellite"
THRESHOLD = 0.10


def classify(green, nir, scl):
    """Return the valid-pixel and water-candidate masks on an aligned grid.

    SCL 4/5/6 correspond to vegetation, bare ground and water. This whitelist
    excludes cloud shadows, clouds, cirrus, snow, unclassified and invalid pixels.
    """
    if not green.shape == nir.shape == scl.shape:
        raise ValueError(
            "Green, near-infrared and scene classification grids must align."
        )
    total = green + nir
    valid = np.isfinite(total) & (total > 0) & np.isin(scl, [4, 5, 6])
    ndwi = np.divide(green - nir, total, out=np.zeros_like(total), where=valid)
    return valid, valid & (ndwi > THRESHOLD)


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    with urlopen(SOURCE, timeout=30) as response:
        item = json.load(response)
    assets = item["assets"]
    projected = transform_bounds("EPSG:4326", "EPSG:3857", *BOUNDS)
    scale = 20 / math.cos(math.radians((BOUNDS[1] + BOUNDS[3]) / 2))
    width = math.ceil((projected[2] - projected[0]) / scale)
    height = math.ceil((projected[3] - projected[1]) / scale)
    grid = dict(
        crs="EPSG:3857",
        transform=from_bounds(*projected, width, height),
        width=width,
        height=height,
    )

    def read(key, resampling, indexes=1):
        with rasterio.open(assets[key]["href"]) as dataset:
            with WarpedVRT(dataset, **grid, resampling=resampling) as aligned:
                return aligned.read(indexes)

    with rasterio.Env(
        GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",
        CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
        GDAL_HTTP_TIMEOUT="45",
    ):

        def reflectance(key):
            dn = read(key, Resampling.bilinear).astype("float32")
            band = assets[key]["raster:bands"][0]
            dn[dn == band["nodata"]] = np.nan
            # This product has already had the BOA additive offset applied in the COGs.
            offset = (
                0.0
                if item["properties"]["earthsearch:boa_offset_applied"]
                else band["offset"]
            )
            return dn * band["scale"] + offset

        green = reflectance("green")
        nir = reflectance("nir")
        scl = read("scl", Resampling.nearest)
        valid, water = classify(green, nir, scl)
        rgb = read("visual", Resampling.bilinear, [1, 2, 3])

    rgba = np.zeros((4, height, width), dtype="uint8")
    rgba[:, water] = np.array([19, 152, 197, 205], dtype="uint8")[:, None]
    for file_name, driver, values in [
        ("thane-creek-water.png", "PNG", rgba),
        ("thane-creek-optical.jpg", "JPEG", rgb),
    ]:
        with rasterio.Env(GDAL_PAM_ENABLED="NO"):
            with rasterio.open(
                OUT / file_name,
                "w",
                driver=driver,
                width=width,
                height=height,
                count=len(values),
                dtype="uint8",
                **({"quality": 85} if driver == "JPEG" else {}),
            ) as dst:
                if driver == "PNG":
                    dst.colorinterp = (
                        ColorInterp.red,
                        ColorInterp.green,
                        ColorInterp.blue,
                        ColorInterp.alpha,
                    )
                dst.write(values)
    stats = dict(
        valid_pixels=int(valid.sum()),
        candidate_pixels=int(water.sum()),
        total_pixels=width * height,
    )
    provenance = dict(
        title="Thane Creek · Sentinel-2 optical observation",
        scene=ITEM,
        acquisition_utc=item["properties"]["datetime"],
        source=SOURCE,
        source_product=item["properties"]["s2:product_uri"],
        attribution="Contains modified Copernicus Sentinel data (2025), accessed through Element 84 Earth Search and the public Sentinel-2 COG archive.",
        assets={key: assets[key]["href"] for key in ("green", "nir", "scl", "visual")},
        leaflet_bounds=[[BOUNDS[1], BOUNDS[0]], [BOUNDS[3], BOUNDS[2]]],
        display_crs="EPSG:3857",
        dimensions=[width, height],
        ground_sampling="Approximately 20 m display grid. Source B03 and B08 are 10 m. Scene classification uses 20 m pixels.",
        observation="True-colour extract from the provider's visual COG.",
        method="Scaled L2A surface reflectance with the COG's applied BOA offset respected. Bilinear B03/B08 resampling, nearest-neighbour SCL. NDWI = (green − near infrared) / (green + near infrared). Water candidate threshold > 0.10.",
        valid_classes=[4, 5, 6],
        interpretation="One dry-season acquisition. Water candidates may include creeks, tidewater, ponds or spectral errors. Detecting flood change requires compatible before-and-after observations and validation. No flood measurements are inferred.",
        **stats,
    )
    (OUT / "source.json").write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(stats)


if __name__ == "__main__":
    build()
