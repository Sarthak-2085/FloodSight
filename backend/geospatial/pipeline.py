"""Metric geometry and terrain processing for the Vasai–Virar study area."""

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.mask import mask
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling

METRIC_CRS = "EPSG:32643"


def load_zones(path):
    frame = gpd.read_file(path)
    if (
        frame.empty
        or frame.crs is None
        or frame.geometry.isna().any()
        or not frame.is_valid.all()
        or not frame.geom_type.isin(["Polygon", "MultiPolygon"]).all()
        or frame.geometry.is_empty.any()
    ):
        raise ValueError("Expected valid non-empty polygons with a declared CRS.")
    frame = frame.to_crs(METRIC_CRS)
    frame["area"] = frame.area / 1_000_000
    return frame


def terrain(zones, dem_path, output):
    """Mean elevation (m) and slope (degrees) from metre-valued DEM."""
    with rasterio.open(dem_path) as src:
        if src.crs is None or src.count != 1:
            raise ValueError(
                "A single-band georeferenced elevation raster is required."
            )
        with WarpedVRT(
            src,
            crs=METRIC_CRS,
            resampling=Resampling.bilinear,
            dtype="float32",
            nodata=np.nan,
        ) as vrt:
            values = []
            for geom in zones.to_crs(METRIC_CRS).geometry:
                data, transform = mask(vrt, [geom], crop=True, filled=False)
                z = data[0].astype(float).filled(np.nan)
                slope = np.full_like(z, np.nan)
                if min(z.shape) >= 2:
                    dy, dx = np.gradient(z, abs(transform.e), abs(transform.a))
                    slope = np.degrees(np.arctan(np.hypot(dx, dy)))
                values.append(
                    [
                        float(np.nanmean(a)) if np.isfinite(a).any() else None
                        for a in (z, slope)
                    ]
                )
    result = zones.copy()
    result[["elevation", "slope"]] = values
    result.to_crs(4326).to_file(output, driver="GeoJSON")
