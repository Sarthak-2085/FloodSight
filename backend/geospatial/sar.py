"""Screen aligned, calibrated, terrain-corrected dB rasters for new open water."""

import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.warp import transform_geom
import json


def detect(before, after, output, permanent_water=None, threshold=-17.0):
    with rasterio.open(before) as ref:
        if ref.count != 1 or ref.crs is None or not np.isfinite(threshold):
            raise ValueError(
                "Provide a georeferenced single-band dB scene and finite threshold."
            )
        previous = ref.read(1, masked=True)

        def aligned(path):
            with rasterio.open(path) as src:
                if src.count != 1 or (src.crs, src.transform, src.shape) != (
                    ref.crs,
                    ref.transform,
                    ref.shape,
                ):
                    raise ValueError("Scene grids, CRS and dimensions must match.")
                return src.read(1, masked=True)

        current = aligned(after)
        wet = (
            (current < threshold)
            & (previous >= threshold)
            & np.isfinite(current)
            & np.isfinite(previous)
        )
        if permanent_water:
            wet &= aligned(permanent_water) == 0
        valid = wet.filled(False)
        polygons = [
            {
                "type": "Feature",
                "properties": {"method": "threshold candidate"},
                "geometry": transform_geom(ref.crs, "EPSG:4326", geom),
            }
            for geom, _ in shapes(
                valid.astype("uint8"), mask=valid, transform=ref.transform
            )
        ]
    with open(output, "w", encoding="utf8") as file:
        json.dump({"type": "FeatureCollection", "features": polygons}, file)
