"""Count infrastructure points per area (shapely) and build the compact file the API serves."""
from __future__ import annotations
from collections import Counter, defaultdict
from shapely.geometry import Point, shape
from shapely import STRtree
from shapely.validation import make_valid


def count_by_area(areas_gj: dict, points_gj: dict) -> dict:
    ids, geoms = [], []
    for f in areas_gj["features"]:
        g = shape(f["geometry"]); g = g if g.is_valid else make_valid(g)
        ids.append(f["properties"]["area_id"]); geoms.append(g)
    tree = STRtree(geoms)
    out = defaultdict(Counter)
    for p in points_gj["features"]:
        x, y = p["geometry"]["coordinates"]
        hit = tree.query(Point(x, y), predicate="intersects")
        if len(hit):
            out[ids[int(hit[0])]][p["properties"]["kind"]] += 1
    return {a: dict(c) for a, c in out.items()}


def compact(points_gj: dict) -> dict:
    return {"source": points_gj.get("source"),
            "points": [{"k": f["properties"]["kind"], "n": f["properties"].get("name", ""),
                        "lat": f["geometry"]["coordinates"][1], "lng": f["geometry"]["coordinates"][0]} for f in points_gj["features"]]}
