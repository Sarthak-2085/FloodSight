"""Extract the 2024 June–September monsoon rainfall total from CHIRPS v3 final monthly grids."""

from pathlib import Path
import numpy as np
import rasterio
from rasterio.windows import from_bounds

BASE = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/tifs/"
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "mmr_rainfall.tif"


def build():
    totals = []
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_TIMEOUT="30"):
        for month in range(6, 10):
            with rasterio.open(BASE + f"chirps-v3.0.2024.{month:02d}.tif") as src:
                window = (
                    from_bounds(72.50, 18.30, 73.75, 20.00, src.transform)
                    .round_offsets()
                    .round_lengths()
                )
                values = (
                    src.read(1, window=window, masked=True)
                    .astype("float32")
                    .filled(np.nan)
                )
                totals.append(np.where(values >= 0, values, np.nan))
                transform = src.window_transform(window)
        total = np.sum(totals, axis=0)
        with rasterio.open(
            OUTPUT,
            "w",
            driver="GTiff",
            count=1,
            width=total.shape[1],
            height=total.shape[0],
            dtype="float32",
            crs="EPSG:4326",
            transform=transform,
            nodata=-9999,
            compress="deflate",
        ) as dst:
            dst.write(np.where(np.isfinite(total), total, -9999), 1)
            dst.set_band_description(
                1, "June–September 2024 accumulated precipitation (mm)"
            )
    print(OUTPUT, total.shape, np.nanmin(total), np.nanmax(total))


if __name__ == "__main__":
    build()
