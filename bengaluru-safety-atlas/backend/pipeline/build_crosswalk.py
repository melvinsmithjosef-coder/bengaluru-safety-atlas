"""Build crosswalk.csv (police station -> ward shares) from boundary overlap. Requires shapely.

  python -m pipeline.build_crosswalk --units stations.geojson --unit-field PS_NAME --areas data/raw/areas.geojson \
      --weight population --out data/raw/crosswalk.csv

share = fraction of a station's counts given to a ward.
  --weight area        proportional to the overlap area (default)
  --weight population  overlap area x the ward's population density (better where wards are uneven; needs population)
This is an ASSUMPTION about where incidents happened inside a station's jurisdiction; the pipeline therefore marks
every apportioned count and lowers confidence.
"""
from __future__ import annotations
import argparse, csv, json, math
from shapely.affinity import scale
from shapely.geometry import shape
from shapely.validation import make_valid

LAT = 12.97  # local scale so that degrees of longitude and latitude are comparable


def _geom(g):
    s = shape(g)
    if not s.is_valid: s = make_valid(s)
    return scale(s, xfact=math.cos(math.radians(LAT)), yfact=1.0, origin=(0, 0))


def build_crosswalk(units_gj, areas_gj, unit_field, weight="area", min_share=0.005):
    warnings, rows = [], []
    areas = [(f["properties"]["area_id"], _geom(f["geometry"]), f["properties"].get("population")) for f in areas_gj["features"]]
    for f in units_gj["features"]:
        uid = str(f["properties"].get(unit_field, "")).strip()
        if not uid: warnings.append("a unit has no id; skipped"); continue
        u = _geom(f["geometry"])
        parts, covered = [], 0.0
        for aid, ag, pop in areas:
            if not u.intersects(ag): continue
            inter = u.intersection(ag).area
            if inter <= 0: continue
            covered += inter
            if weight == "population":
                if not pop or ag.area == 0: warnings.append(f"unit {uid}: ward {aid} has no population; ignored for weighting"); continue
                parts.append((aid, pop * inter / ag.area))
            else:
                parts.append((aid, inter))
        if u.area and covered / u.area < 0.9:
            warnings.append(f"unit {uid}: only {covered / u.area:.0%} of its area lies inside the ward set")
        tot = sum(w for _, w in parts)
        if tot <= 0: warnings.append(f"unit {uid}: overlaps no ward; its counts cannot be mapped"); continue
        kept = [(a, w / tot) for a, w in parts if w / tot >= min_share]
        k = sum(s for _, s in kept)
        rows += [{"unit_id": uid, "area_id": a, "share": f"{s / k:.6f}"} for a, s in kept]
    return rows, warnings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", required=True); ap.add_argument("--unit-field", required=True)
    ap.add_argument("--areas", default="data/raw/areas.geojson"); ap.add_argument("--weight", choices=["area", "population"], default="area")
    ap.add_argument("--out", default="data/raw/crosswalk.csv")
    a = ap.parse_args()
    rows, warns = build_crosswalk(json.load(open(a.units)), json.load(open(a.areas)), a.unit_field, a.weight)
    for w in warns[:30]: print("warning:", w)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["unit_id", "area_id", "share"]); w.writeheader(); w.writerows(rows)
    print(f"wrote {len(rows)} rows to {a.out}")


if __name__ == "__main__":
    main()
