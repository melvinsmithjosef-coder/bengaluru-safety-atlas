import importlib, json, subprocess, sys, os
from pathlib import Path


def _client(tmp_path, monkeypatch, rate="1000"):
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, "scripts/make_demo_data.py"], cwd=root, check=True)
    out = tmp_path / "atlas.json"
    subprocess.run([sys.executable, "-m", "pipeline.run", "--areas", "data/raw/areas.geojson", "--incidents", "data/raw/incidents.csv",
                    "--sources", "data/raw/sources.json", "--out", str(out)], cwd=root, check=True)
    monkeypatch.setenv("ATLAS_DATA", str(out)); monkeypatch.setenv("ATLAS_RATE_PER_MIN", rate)
    import app.main as m
    importlib.reload(m)
    from fastapi.testclient import TestClient
    return TestClient(m.app)


def test_etag_gives_304_and_changes_with_query(tmp_path, monkeypatch):
    c = _client(tmp_path, monkeypatch)
    r = c.get("/v1/areas?layer=road")
    tag = r.headers["etag"]
    assert r.headers["cache-control"] == "no-cache"
    assert c.get("/v1/areas?layer=road", headers={"If-None-Match": tag}).status_code == 304
    assert c.get("/v1/areas?layer=women", headers={"If-None-Match": tag}).status_code == 200   # different data, different tag


def test_gzip_and_security_header(tmp_path, monkeypatch):
    c = _client(tmp_path, monkeypatch)
    r = c.get("/v1/areas", headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("content-encoding") == "gzip" and r.headers["x-content-type-options"] == "nosniff"


def test_rate_limit(tmp_path, monkeypatch):
    c = _client(tmp_path, monkeypatch, rate="5")
    codes = [c.get("/v1/meta").status_code for _ in range(7)]
    assert codes[:5] == [200] * 5 and codes[5:] == [429, 429]
    assert c.get("/health").status_code == 200          # health checks are never limited
