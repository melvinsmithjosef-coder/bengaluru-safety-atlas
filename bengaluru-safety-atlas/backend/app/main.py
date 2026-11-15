import hashlib, json, os, time
from collections import defaultdict, deque
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.gzip import GZipMiddleware

DATA = Path(os.getenv("ATLAS_DATA", "data/processed/atlas.json"))
LAYERS = ["overall", "women", "crime", "road"]
INFRA_KINDS = ["hospital", "police", "bus_stop", "metro", "park", "street_lamp", "cctv"]
_D = DATA.parent
app = FastAPI(title="Bengaluru Safety Atlas API", version="0.6.0")
app.add_middleware(GZipMiddleware, minimum_size=1000)

RATE = int(os.getenv("ATLAS_RATE_PER_MIN", "120"))          # requests per client per minute; 0 disables
TRUST_PROXY = os.getenv("ATLAS_TRUST_PROXY", "") == "1"      # set to 1 only when behind Caddy/nginx
_hits: dict[str, deque] = defaultdict(deque)


@app.middleware("http")
async def guard(request: Request, call_next):
    if RATE and request.url.path != "/health":
        ip = request.client.host if request.client else "?"
        if TRUST_PROXY and request.headers.get("x-forwarded-for"):
            ip = request.headers["x-forwarded-for"].split(",")[0].strip()
        now, q = time.monotonic(), _hits[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= RATE:
            return JSONResponse({"detail": "Too many requests"}, status_code=429, headers={"Retry-After": "60"})
        q.append(now)
        if len(_hits) > 5000:                                  # drop idle clients so memory stays bounded
            for k in [k for k, v in _hits.items() if not v or now - v[-1] > 60]:
                _hits.pop(k, None)
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def _etag(request: Request, response: Response, *parts):
    """Lets clients revalidate cheaply: unchanged data -> 304 with no body."""
    tag = '"' + hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:16] + '"'
    headers = {"ETag": tag, "Cache-Control": "no-cache"}
    response.headers.update(headers)
    if request.headers.get("if-none-match") == tag:
        return Response(status_code=304, headers=headers)
    return None


def _mtime(name: str) -> int:
    p = _D / name
    return p.stat().st_mtime_ns if p.exists() else 0


@lru_cache(maxsize=2)
def _load(mtime: float):
    return json.loads(DATA.read_text())


def atlas():
    if not DATA.exists():
        raise HTTPException(503, "Dataset not built yet. Run the pipeline first.")
    return _load(DATA.stat().st_mtime)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/v1/meta")
def meta():
    return atlas()["meta"]


@app.get("/v1/layers")
def layers():
    return [{"id": l} for l in LAYERS]


def _layer_at(ar, layer, year):
    if year is None or str(year) == str(ar["history"] and max(ar["history"], key=int)):
        return ar["layers"][layer]
    h = ar["history"].get(str(year), {}).get(layer)
    if h is None:
        raise HTTPException(400, "year is not an available period")
    return dict(h, coverage=0.0)  # history keeps zone/score/confidence only


@app.get("/v1/periods")
def periods():
    return atlas()["meta"].get("periods", [])


@app.get("/v1/compare")
def compare(layer: str = Query("overall"), start: int = Query(...), end: int = Query(...)):
    """Per-area change between two reporting periods. Only areas with a classification in both are compared."""
    if layer not in LAYERS:
        raise HTTPException(400, f"layer must be one of {LAYERS}")
    out = []
    for ar in atlas()["areas"]:
        a = ar["history"].get(str(start), {}).get(layer)
        b = ar["history"].get(str(end), {}).get(layer)
        if a is None or b is None:
            raise HTTPException(400, "start/end must be available periods")
        if a["zone"] == "grey" or b["zone"] == "grey":
            continue
        out.append({"area_id": ar["area_id"], "name": ar["name"], "from": a["zone"], "to": b["zone"],
                    "score_change": round(b["score"] - a["score"], 1)})
    out.sort(key=lambda r: -abs(r["score_change"]))
    return {"layer": layer, "start": start, "end": end,
            "note": "Score change is a change in rank among areas, not a change in the number of incidents.", "changes": out}


@app.get("/v1/areas")
def areas(request: Request, response: Response, layer: str = Query("overall"), year: int | None = Query(None)):
    if layer not in LAYERS:
        raise HTTPException(400, f"layer must be one of {LAYERS}")
    a = atlas()
    if (r := _etag(request, response, "areas", layer, year, _mtime(DATA.name))):
        return r
    feats = []
    for ar in a["areas"]:
        L = _layer_at(ar, layer, year)
        feats.append({"type": "Feature", "geometry": ar["geometry"], "properties": {
            "area_id": ar["area_id"], "name": ar["name"], "ward_no": ar["ward_no"],
            "zone": L["zone"], "score": L["score"], "confidence": L["confidence"],
            "coverage": L.get("coverage", 0.0)}})
    return {"type": "FeatureCollection", "meta": a["meta"], "features": feats}


@app.get("/v1/areas/{area_id}")
def area(area_id: str):
    for ar in atlas()["areas"]:
        if ar["area_id"] == area_id:
            return {k: v for k, v in ar.items() if k != "geometry"}
    raise HTTPException(404, "Unknown area")


@app.get("/v1/sources")
def sources(request: Request, response: Response):
    a = atlas()
    if (r := _etag(request, response, "sources", _mtime(DATA.name))):
        return r
    return a["sources"]


def _optional(name):
    p = _D / name
    return json.loads(p.read_text()) if p.exists() else None


@app.get("/v1/infrastructure")
def infrastructure(south: float, west: float, north: float, east: float,
                   kind: str = Query(""), limit: int = Query(500, le=1000)):
    """Points inside a bounding box. A box is required so the phone never downloads the whole city."""
    kinds = {k for k in kind.split(",") if k}
    if not kinds <= set(INFRA_KINDS):
        raise HTTPException(400, f"kind must be a comma-separated subset of {INFRA_KINDS}")
    d = _optional("infrastructure.json")
    if d is None:
        return {"source": None, "truncated": False, "points": []}
    hit = [p for p in d["points"] if (not kinds or p["k"] in kinds) and south <= p["lat"] <= north and west <= p["lng"] <= east]
    return {"source": d["source"], "truncated": len(hit) > limit, "points": hit[:limit]}


@app.get("/v1/hotspots")
def hotspots(year: int | None = Query(None)):
    d = _optional("hotspots.json") or {"hotspots": [], "sources": []}
    hs = [h for h in d["hotspots"] if year is None or h["year"] == year]
    return {"sources": d["sources"], "hotspots": sorted(hs, key=lambda h: -h["weight"])[:300]}


@app.get("/v1/stations")
def stations(request: Request, response: Response):
    if (r := _etag(request, response, "stations", _mtime("stations.geojson"))):
        return r
    return _optional("stations.geojson") or {"type": "FeatureCollection", "features": []}
