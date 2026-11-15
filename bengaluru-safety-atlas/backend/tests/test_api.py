import json, os, subprocess, sys
from pathlib import Path


def test_api_roundtrip(tmp_path):
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, "scripts/make_demo_data.py"], cwd=root, check=True)
    out = tmp_path / "atlas.json"
    subprocess.run([sys.executable, "-m", "pipeline.run", "--areas", "data/raw/areas.geojson",
                    "--incidents", "data/raw/incidents.csv", "--sources", "data/raw/sources.json",
                    "--out", str(out)], cwd=root, check=True)
    os.environ["ATLAS_DATA"] = str(out)
    from fastapi.testclient import TestClient
    import importlib, app.main as m
    importlib.reload(m)
    c = TestClient(m.app)
    gj = c.get("/v1/areas?layer=overall").json()
    zones = {f["properties"]["area_id"]: f["properties"]["zone"] for f in gj["features"]}
    assert zones["demo-12"] == "grey"           # no data -> unknown, not green
    assert c.get("/v1/areas/demo-01").json()["layers"]["road"]["explanation"]
    assert c.get("/v1/areas?layer=bogus").status_code == 400
    assert gj["meta"]["synthetic"] is True


def test_history_and_compare(tmp_path):
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, "scripts/make_demo_data.py"], cwd=root, check=True)
    out = tmp_path / "atlas.json"
    subprocess.run([sys.executable, "-m", "pipeline.run", "--areas", "data/raw/areas.geojson",
                    "--incidents", "data/raw/incidents.csv", "--sources", "data/raw/sources.json",
                    "--out", str(out)], cwd=root, check=True)
    atlas = json.loads(out.read_text())
    assert atlas["meta"]["periods"] == [2021, 2022, 2023]
    # a 2021 snapshot must not use 2022/2023 data: demo-11 only has 2023 data -> unknown in 2021 and 2022
    a11 = next(a for a in atlas["areas"] if a["area_id"] == "demo-11")
    assert a11["history"]["2021"]["overall"]["zone"] == "grey"
    os.environ["ATLAS_DATA"] = str(out)
    from fastapi.testclient import TestClient
    import importlib, app.main as m
    importlib.reload(m)
    c = TestClient(m.app)
    assert c.get("/v1/periods").json() == [2021, 2022, 2023]
    assert c.get("/v1/areas?layer=road&year=2022").status_code == 200
    assert c.get("/v1/areas?year=1999").status_code == 400
    cmp = c.get("/v1/compare?layer=overall&start=2021&end=2023").json()
    assert all(r["from"] != "grey" and r["to"] != "grey" for r in cmp["changes"])
    assert c.get("/v1/compare?start=1&end=2").status_code == 400
