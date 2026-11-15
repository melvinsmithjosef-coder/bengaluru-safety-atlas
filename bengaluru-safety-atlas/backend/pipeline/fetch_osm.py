"""Fetch infrastructure points from OpenStreetMap via Overpass and write data/raw/infrastructure.geojson.

  python -m pipeline.fetch_osm --out data/raw/infrastructure.geojson

Data (c) OpenStreetMap contributors, ODbL. OSM is volunteer-mapped: street lamps and CCTV are only sparsely
tagged and metro stations are tagged inconsistently, so counts are lower bounds, never proof of absence.
Parsing is tested on canned responses; the live call itself has not been run from the authoring environment.
"""
from __future__ import annotations
import argparse, json, urllib.parse, urllib.request

BBOX = (12.70, 77.30, 13.25, 77.90)   # south, west, north, east
ENDPOINT = "https://overpass-api.de/api/interpreter"
KINDS = ["hospital", "police", "bus_stop", "metro", "park", "street_lamp", "cctv"]
SPARSE = {"street_lamp", "cctv", "metro"}

QUERY = """[out:json][timeout:180];
(
 nwr["amenity"="hospital"]({b});
 nwr["amenity"="police"]({b});
 node["highway"="bus_stop"]({b});
 nwr["railway"="station"]["station"="subway"]({b});
 nwr["leisure"="park"]({b});
 node["highway"="street_lamp"]({b});
 node["man_made"="surveillance"]({b});
);
out center tags;"""


def classify(tags: dict) -> str | None:
    if tags.get("amenity") == "hospital": return "hospital"
    if tags.get("amenity") == "police": return "police"
    if tags.get("highway") == "bus_stop": return "bus_stop"
    if tags.get("railway") == "station" and tags.get("station") == "subway": return "metro"
    if tags.get("leisure") == "park": return "park"
    if tags.get("highway") == "street_lamp": return "street_lamp"
    if tags.get("man_made") == "surveillance": return "cctv"
    return None


def parse_overpass(resp: dict) -> dict:
    pts = []
    for e in resp.get("elements", []):
        tags = e.get("tags") or {}
        kind = classify(tags)
        c = e if "lat" in e else e.get("center")
        if not kind or not c or "lat" not in c: continue
        pts.append({"type": "Feature", "properties": {"kind": kind, "name": tags.get("name", ""), "osm": f'{e["type"]}/{e["id"]}'},
                    "geometry": {"type": "Point", "coordinates": [round(c["lon"], 6), round(c["lat"], 6)]}})
    stamp = (resp.get("osm3s") or {}).get("timestamp_osm_base", "")[:10]
    return {"type": "FeatureCollection",
            "source": {"id": "osm", "name": "OpenStreetMap infrastructure points", "publisher": "OpenStreetMap contributors",
                       "url": "https://www.openstreetmap.org/copyright", "licence": "ODbL 1.0", "resolution": "point", "published": stamp},
            "features": pts}


def fetch() -> dict:
    body = urllib.parse.urlencode({"data": QUERY.format(b=",".join(map(str, BBOX)))}).encode()
    req = urllib.request.Request(ENDPOINT, body, {"User-Agent": "bengaluru-safety-atlas/0.4 (personal project)"})
    with urllib.request.urlopen(req, timeout=240) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="data/raw/infrastructure.geojson")
    gj = parse_overpass(fetch())
    json.dump(gj, open(ap.parse_args().out, "w"))
    from collections import Counter
    print("points:", dict(Counter(f["properties"]["kind"] for f in gj["features"])))


if __name__ == "__main__":
    main()
