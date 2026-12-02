"""Reproduce the illustrative analysis zones from a hand-drawn study envelope."""

import json
from pathlib import Path
from shapely import MultiPoint, Polygon, Point, voronoi_polygons
from shapely.geometry import mapping

rows = [
    ("Arnala", 72.76, 19.461, 6, 1.4, 120),
    ("Agashi", 72.784, 19.455, 15, 2.3, 1080),
    ("Bolinj", 72.802, 19.455, 19, 3.4, 1580),
    ("Virar West", 72.811, 19.465, 21, 2.1, 1420),
    ("Virar East", 72.838, 19.451, 58, 8.2, 1900),
    ("Chandansar", 72.86, 19.47, 82, 12, 2450),
    ("Nirmal", 72.772, 19.422, 9, 1.2, 550),
    ("Nalasopara West", 72.8, 19.422, 22, 4.5, 1450),
    ("Nalasopara East", 72.83, 19.421, 39, 5.6, 1600),
    ("Pelhar", 72.86, 19.434, 60, 7, 1940),
    ("Rangaon", 72.765, 19.39, 8, 1.8, 320),
    ("Sandor", 72.792, 19.375, 14, 3.5, 1220),
    ("Vasai Road", 72.818, 19.383, 26, 3.2, 1470),
    ("Waliv", 72.853, 19.406, 46, 6, 1700),
    ("Sativali", 72.88, 19.413, 71, 11.2, 2100),
    ("Vasai West", 72.802, 19.351, 11, 2.4, 450),
    ("Naigaon", 72.846, 19.346, 7, 1.5, 340),
    ("Juchandra", 72.876, 19.365, 37, 5, 1360),
]
outline = Polygon(
    [
        (72.749, 19.469),
        (72.768, 19.479),
        (72.799, 19.474),
        (72.824, 19.492),
        (72.853, 19.484),
        (72.869, 19.489),
        (72.88, 19.468),
        (72.872, 19.452),
        (72.89, 19.436),
        (72.885, 19.422),
        (72.899, 19.405),
        (72.886, 19.394),
        (72.903, 19.375),
        (72.889, 19.356),
        (72.871, 19.348),
        (72.864, 19.329),
        (72.833, 19.324),
        (72.814, 19.335),
        (72.793, 19.33),
        (72.783, 19.346),
        (72.772, 19.352),
        (72.778, 19.366),
        (72.759, 19.376),
        (72.757, 19.4),
        (72.765, 19.414),
        (72.756, 19.429),
        (72.759, 19.442),
        (72.748, 19.454),
    ]
)
cells = voronoi_polygons(
    MultiPoint([(r[1], r[2]) for r in rows]), extend_to=outline.envelope
)
features = []
for i, (name, x, y, e, s, d) in enumerate(rows, 1):
    geom = next(poly for poly in cells.geoms if poly.covers(Point(x, y))).intersection(
        outline
    )
    features.append(
        dict(
            type="Feature",
            geometry=mapping(geom),
            properties=dict(id=f"Z{i:02}", name=name, elevation=e, slope=s, distance=d),
        )
    )
Path(__file__).with_name("zones.geojson").write_text(
    json.dumps(dict(type="FeatureCollection", features=features)), encoding="utf8"
)
