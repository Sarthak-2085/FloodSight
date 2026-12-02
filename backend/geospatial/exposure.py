"""Crop 2020 GHSL equal-area population and built-up data to the MMR.

Run python -m backend.geospatial.exposure to recreate the bundled exposure raster.
Optional --cache-dir reuses downloaded JRC ZIPs across runs.
"""

import argparse
from contextlib import ExitStack
import json
import math
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
import rasterio
from rasterio.warp import transform_bounds
from rasterio.windows import Window, from_bounds

ROOT = Path(__file__).resolve().parents[1] / "data"
BBOX = (72.56, 18.44, 73.7, 19.88)
BASE = "https://jeodpp.jrc.ec.europa.eu/ftp/jrc-opendata/GHSL"
TYPES = {"pop": "GHS_POP", "built": "GHS_BUILT_S"}
SOURCES = {
    key: f"{BASE}/{product}_GLOBE_R2023A/{product}_E2020_GLOBE_R2023A_54009_100/V1-0/tiles/{product}_E2020_GLOBE_R2023A_54009_100_V1_0_R7_C26.zip"
    for key, product in TYPES.items()
}
NODATA = -9999.0


def build(cache):
    cache.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as temp, ExitStack() as handles:
        datasets = []
        for name, url in SOURCES.items():
            archive = cache / (name + ".zip")
            if not archive.exists():
                partial = archive.with_suffix(".part")
                with urlopen(url, timeout=120) as response, partial.open("wb") as out:
                    copyfileobj(response, out)
                partial.replace(archive)
            with ZipFile(archive) as z:
                filename = next(f for f in z.namelist() if f.endswith(".tif"))
                dest = Path(temp) / (name + ".tif")
                with z.open(filename) as member, dest.open("wb") as out:
                    copyfileobj(member, out)
                datasets.append(handles.enter_context(rasterio.open(dest)))

        reference = datasets[0]
        if any(
            ds.crs != reference.crs
            or ds.transform != reference.transform
            or ds.shape != reference.shape
            for ds in datasets
        ):
            raise ValueError(
                "Both sources must have identical native equal-area grids."
            )
        if reference.crs.to_string() != "ESRI:54009" or reference.res != (100.0, 100.0):
            raise ValueError("Expected 100 m Mollweide equal-area source cells.")
        coverage = transform_bounds("EPSG:4326", reference.crs, *BBOX)
        raw = from_bounds(*coverage, reference.transform)
        left, top = math.floor(raw.col_off), math.floor(raw.row_off)
        window = Window(
            left,
            top,
            math.ceil(raw.col_off + raw.width) - left,
            math.ceil(raw.row_off + raw.height) - top,
        )
        if window != window.intersection(
            Window(0, 0, reference.width, reference.height)
        ):
            raise ValueError(
                "Requested coverage extends beyond the selected source tile."
            )
        ROOT.mkdir(exist_ok=True)
        tif = ROOT / "mmr_exposure.tif"
        with rasterio.open(
            tif,
            "w",
            driver="GTiff",
            dtype="float32",
            count=2,
            width=int(window.width),
            height=int(window.height),
            transform=reference.window_transform(window),
            crs=reference.crs,
            nodata=NODATA,
            compress="deflate",
            predictor=3,
            tiled=True,
        ) as out:
            out.update_tags(
                source="European Commission, Joint Research Centre (JRC), GHSL R2023A",
                epoch="2020",
            )
            for band, (dataset, factor, label) in enumerate(
                zip(
                    datasets,
                    [100.0, 0.01],
                    ["population_density_people_per_km2", "built_up_surface_percent"],
                ),
                start=1,
            ):
                values = (
                    dataset.read(1, window=window, masked=True).astype("float32")
                    * factor
                )
                out.write(values.filled(NODATA), band)
                out.set_band_description(band, label)
        record = dict(
            provider="European Commission, Joint Research Centre (JRC), Global Human Settlement Layer. Data source attribution is required when reusing.",
            edition="R2023A, epoch 2020, 100 m native World Mollweide grid (ESRI:54009)",
            source_tile="R7_C26",
            source_archives=SOURCES,
            area_of_interest_wgs84_west_south_east_north=BBOX,
            processing="Native equal-area crop enclosing the geographic area of interest; no resampling. Source nodata preserved. Each 100 m square is 0.01 km².",
            band_1="Estimated residential population per square kilometre: GHSL GHS-POP persons per 100 m cell multiplied by 100.",
            band_2="Built-up surface area fraction in percent: GHSL GHS-BUILT-S square metres of built-up surface per 10,000 m² cell divided by 100.",
            interpretation="Modelled 2020 residential population and mapped built-up surface. These are historical exposure/context estimates; population is not a hazard label. Built-up surface measures building footprint rather than all impermeable surfaces.",
            references=[
                "https://human-settlement.emergency.copernicus.eu/ghs_pop2023.php",
                "https://human-settlement.emergency.copernicus.eu/ghs_buS2023.php",
            ],
        )
        (ROOT / "mmr_exposure.source.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf8"
        )
        return tif


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path)
    args = parser.parse_args()
    if args.cache_dir:
        print(build(args.cache_dir))
    else:
        with TemporaryDirectory() as cache:
            print(build(Path(cache)))
