"""Ingest + validate + score.  Usage:
  python -m pipeline.run --areas data/raw/areas.geojson --incidents data/raw/incidents.csv \
      --sources data/raw/sources.json [--crosswalk data/raw/crosswalk.csv] --out data/processed/atlas.json

incidents.csv columns: unit_id,resolution,layer,category,year,count,source_id,published
  resolution = ward | police_station.  Anything coarser (city, district, state) is REJECTED:
  it is never spread over neighbourhoods.
crosswalk.csv columns: unit_id,area_id,share   (police-station -> ward area shares, summing to <= 1)
"""
from __future__ import annotations

import argparse, csv, json
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

from app.scoring import DEFAULT_CFG, METHOD_VERSION, LayerInput, compute_layer, compute_overall

LAYERS = ("crime", "women", "road")
ALLOWED_RES = {"ward", "police_station"}


def read_csv(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def build(areas_gj: dict, rows: list[dict], sources: list[dict], crosswalk: list[dict] | None, today: date, cfg=None, infra_counts: dict | None = None):
    cfg = cfg or DEFAULT_CFG
    report = {"rejected": [], "unknown_units": set(), "rows_used": 0}
    feats = {f["properties"]["area_id"]: f for f in areas_gj["features"]}
    xw = defaultdict(list)
    for r in crosswalk or []:
        xw[r["unit_id"]].append((r["area_id"], float(r["share"])))

    acc = {l: defaultdict(lambda: defaultdict(float)) for l in LAYERS}
    cats = {l: defaultdict(lambda: defaultdict(float)) for l in LAYERS}
    pub = {l: defaultdict(str) for l in LAYERS}
    appo = {l: defaultdict(float) for l in LAYERS}
    tot = {l: defaultdict(float) for l in LAYERS}
    used_sources = set()
    for n, r in enumerate(rows, start=2):
        try:
            layer, res, year, cnt = r["layer"], r["resolution"], int(r["year"]), float(r["count"])
            if layer not in LAYERS: raise ValueError(f"unknown layer '{layer}'")
            if res not in ALLOWED_RES: raise ValueError(f"resolution '{res}' is too coarse to map; not spread over areas")
            if cnt < 0 or not 1990 <= year <= date.today().year + 1: raise ValueError("count/year out of range")
        except (KeyError, ValueError) as e:
            report["rejected"].append({"line": n, "reason": str(e)}); continue
        sev = cfg["severity"].get(layer, {}).get(r["category"], 1.0)
        if res == "ward":
            targets = [(r["unit_id"], 1.0, False)] if r["unit_id"] in feats else []
        else:
            targets = [(a, s, True) for a, s in xw.get(r["unit_id"], []) if a in feats]
        if not targets:
            report["unknown_units"].add(r["unit_id"]); continue
        for aid, share, apportioned in targets:
            v = cnt * share * sev
            acc[layer][aid][year] += v
            cats[layer][aid][r["category"]] += v
            tot[layer][aid] += v
            if apportioned: appo[layer][aid] += v
            pub[layer][aid] = max(pub[layer][aid], r["published"])
        used_sources.add(r["source_id"]); report["rows_used"] += 1

    W = cfg["window_years"]
    names = {a: f["properties"]["name"] for a, f in feats.items()}
    all_years = sorted({y for l in LAYERS for a in acc[l].values() for y in a})

    def score_as_of(as_of):
        """Score using only data up to `as_of`; freshness is judged as of mid-year after it."""
        snap_today = date(as_of + 1, 6, 30) if as_of else today
        layer_res = {}
        for layer in LAYERS:
            window = set(range(as_of - W + 1, as_of + 1))
            inputs = []
            for aid, f in feats.items():
                p = f["properties"]
                pop = p.get("female_population") if layer == "women" and p.get("female_population") else p.get("population")
                yrs = {y: v for y, v in acc[layer].get(aid, {}).items() if y in window}
                apshare = (appo[layer][aid] / tot[layer][aid]) if tot[layer].get(aid) else 0.0
                inputs.append(LayerInput(
                    area_id=aid, name=p["name"],
                    count_per_year=(sum(yrs.values()) / len(yrs)) if yrs else 0.0,
                    exposure=(pop or 0) / 1e5, years_present=len(yrs), window_years=W,
                    latest_year=max(yrs) if yrs else None, latest_published=pub[layer].get(aid) or None,
                    apportioned_share=apshare, categories={k: v for k, v in cats[layer].get(aid, {}).items()},
                ))
            layer_res[layer] = compute_layer(inputs, snap_today, cfg)
        layer_res["overall"] = compute_overall({l: layer_res[l] for l in LAYERS}, names, snap_today, cfg)
        return layer_res

    periods = all_years[-4:]                       # most recent four reporting years
    snaps = {y: score_as_of(y) for y in periods}
    layer_res = snaps[periods[-1]] if periods else score_as_of(today.year - 1)

    out_areas = []
    for aid, f in feats.items():
        p = f["properties"]
        out_areas.append({
            "area_id": aid, "name": p["name"], "ward_no": p.get("ward_no"),
            "population": p.get("population"), "infrastructure": (infra_counts or {}).get(aid, p.get("infrastructure", {})),
            "geometry": f["geometry"],
            "layers": {l: layer_res[l][aid] for l in layer_res},
            "history": {str(y): {l: {k: snaps[y][l][aid][k] for k in ("zone", "score", "confidence")} for l in snaps[y]} for y in periods},
        })
    dates = [a["layers"]["overall"]["latest_data"] for a in out_areas if a["layers"]["overall"]["latest_data"]]
    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "method_version": METHOD_VERSION, "config": {k: cfg[k] for k in ("red_pct", "green_pct", "window_years", "layer_weights")},
        "latest_data_date": max(dates) if dates else None,
        "periods": periods,
        "synthetic": bool(areas_gj.get("synthetic")),
        "limitations": [
            "Rates use residential population as the denominator; commuter and visitor exposure is not modelled.",
            "Registered FIRs are not convictions and reflect reporting behaviour as well as incidence.",
            "Police-station data apportioned to wards lowers confidence and is flagged.",
            "Absence of data is shown as UNKNOWN, never as safe.",
            "Infrastructure points come from OpenStreetMap volunteers; street lamps, CCTV and metro stations are incompletely tagged, so counts are lower bounds.",
        ],
    }
    report["unknown_units"] = sorted(report["unknown_units"])
    return {"meta": meta, "areas": out_areas,
            "sources": [s for s in sources if s["id"] in used_sources]}, report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--areas", required=True); ap.add_argument("--incidents", required=True)
    ap.add_argument("--sources", required=True); ap.add_argument("--crosswalk")
    ap.add_argument("--out", default="data/processed/atlas.json")
    ap.add_argument("--infrastructure", help="infrastructure.geojson from pipeline.fetch_osm")
    a = ap.parse_args()
    areas = json.load(open(a.areas)); sources = json.load(open(a.sources)); counts = None; infra = None
    if a.infrastructure:
        from pipeline.infra import count_by_area, compact
        pts = json.load(open(a.infrastructure)); counts = count_by_area(areas, pts); infra = compact(pts)
        if pts.get("source"): sources = sources + [pts["source"]]
    atlas, rep = build(areas, read_csv(a.incidents), sources,
                       read_csv(a.crosswalk) if a.crosswalk else None, date.today(), infra_counts=counts)
    if infra:
        atlas["sources"].append(infra["source"])
        json.dump(infra, open(Path(a.out).with_name("infrastructure.json"), "w"))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    json.dump(atlas, open(a.out, "w"))
    print(f"rows used: {rep['rows_used']}, rejected: {len(rep['rejected'])}, unmatched units: {len(rep['unknown_units'])}")
    for r in rep["rejected"][:20]: print("  rejected line", r["line"], "-", r["reason"])


if __name__ == "__main__":
    main()
