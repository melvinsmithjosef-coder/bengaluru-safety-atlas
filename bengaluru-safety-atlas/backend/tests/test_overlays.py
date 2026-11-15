import json, os, subprocess, sys
from pathlib import Path
from pipeline.fetch_osm import parse_overpass
from pipeline.infra import count_by_area, compact
from pipeline.hotspots import build_hotspots

RESP = {"osm3s": {"timestamp_osm_base": "2026-11-10T08:00:00Z"}, "elements": [
    {"type": "node", "id": 1, "lat": 12.91, "lon": 77.51, "tags": {"amenity": "hospital", "name": "H1"}},
    {"type": "way", "id": 2, "center": {"lat": 12.91, "lon": 77.53}, "tags": {"leisure": "park"}},
    {"type": "node", "id": 3, "lat": 12.91, "lon": 77.51, "tags": {"highway": "bus_stop"}},
    {"type": "node", "id": 4, "lat": 12.91, "lon": 77.51, "tags": {"shop": "bakery"}},
    {"type": "node", "id": 5, "lat": 12.95, "lon": 77.90, "tags": {"man_made": "surveillance"}}]}


def sq(x, y, s=0.02):
    return {"type": "Polygon", "coordinates": [[[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]]]}


def test_parse_and_count():
    gj = parse_overpass(RESP)
    assert [f["properties"]["kind"] for f in gj["features"]] == ["hospital", "park", "bus_stop", "cctv"]
    assert gj["source"]["published"] == "2026-11-10" and gj["source"]["licence"].startswith("ODbL")
    areas = {"features": [{"properties": {"area_id": "A"}, "geometry": sq(77.50, 12.90)},
                          {"properties": {"area_id": "B"}, "geometry": sq(77.52, 12.90)}]}
    c = count_by_area(areas, gj)
    assert c == {"A": {"hospital": 1, "bus_stop": 1}, "B": {"park": 1}}   # the cctv point is outside every area
    assert len(compact(gj)["points"]) == 4


def row(**k):
    return {**dict(label="Silk Board junction", lat="12.917", lng="77.623", year="2023", fatal="2", grievous="3", minor="10",
                   source_id="s", published="2024-02-01"), **k}


def test_hotspots_validation():
    ok, errs, _ = build_hotspots([row()], [{"id": "s"}])
    assert errs == [] and ok[0]["weight"] == round(2 + 1.5 + 2.0, 2)
    _, errs, _ = build_hotspots([row(lat="30.0"), row(fatal="0", grievous="0", minor="0"), row(source_id="x")], [{"id": "s"}])
    assert len(errs) == 3
    bad = [dict(row(), victim_age="31"), ]
    assert build_hotspots([dict(row(), age="31")], [{"id": "s"}])[1][0].startswith("personal")


def test_overlay_endpoints(tmp_path):
    (tmp_path / "atlas.json").write_text(json.dumps({"meta": {}, "areas": [], "sources": []}))
    (tmp_path / "infrastructure.json").write_text(json.dumps(compact(parse_overpass(RESP))))
    (tmp_path / "hotspots.json").write_text(json.dumps({"hotspots": [dict(label="x", lat=12.9, lng=77.6, year=2023, fatal=1, grievous=0, minor=0, weight=1.0, source_id="s")], "sources": []}))
    os.environ["ATLAS_DATA"] = str(tmp_path / "atlas.json")
    from fastapi.testclient import TestClient
    import importlib, app.main as m
    importlib.reload(m); c = TestClient(m.app)
    r = c.get("/v1/infrastructure?south=12.9&west=77.5&north=12.92&east=77.55&kind=hospital,park").json()
    assert {p["k"] for p in r["points"]} == {"hospital", "park"}
    assert c.get("/v1/infrastructure?south=12.9&west=77.5&north=12.92&east=77.55&kind=zoo").status_code == 400
    assert c.get("/v1/infrastructure?south=12.9").status_code == 422        # bbox is mandatory
    assert len(c.get("/v1/hotspots?year=2023").json()["hotspots"]) == 1 and c.get("/v1/hotspots?year=2020").json()["hotspots"] == []
    assert c.get("/v1/stations").json()["features"] == []
