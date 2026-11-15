"""Turn a ward-boundary GeoJSON (plus optional population CSV) into data/raw/areas.geojson.

  python -m pipeline.import_boundaries --in wards.geojson --name-field KGISWardName --ward-field KGISWardNo \
      --population population.csv --pop-key ward_no --out data/raw/areas.geojson

Needs WGS84 lon/lat. If your file is projected, convert first:  ogr2ogr -t_srs EPSG:4326 out.geojson in.shp
Exits non-zero on errors; warnings (e.g. missing population) are printed but allowed: such areas end up UNKNOWN.
"""
from __future__ import annotations
import argparse, csv, json, re, sys

BBOX = (77.2, 12.7, 77.95, 13.35)   # generous box around Bengaluru; catches swapped/projected coordinates


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def _points(coords):
    if coords and isinstance(coords[0], (int, float)):
        yield coords
    else:
        for c in coords:
            yield from _points(c)


def _rings(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for p in polys:
        yield from p


def import_boundaries(gj, name_field, id_field=None, ward_field=None, pop_rows=None, pop_key="ward_no"):
    errors, warnings, out, seen = [], [], [], set()
    pops = {str(r[pop_key]).strip(): r for r in (pop_rows or [])}
    for n, f in enumerate(gj.get("features", []), 1):
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        tag = f"feature {n}"
        name = str(p.get(name_field) or "").strip()
        if not name:
            errors.append(f"{tag}: missing name in field '{name_field}'"); continue
        if g.get("type") not in ("Polygon", "MultiPolygon"):
            errors.append(f"{tag} ({name}): geometry must be Polygon or MultiPolygon"); continue
        bad = False
        for ring in _rings(g):
            if len(ring) < 4 or ring[0] != ring[-1]:
                errors.append(f"{tag} ({name}): ring is not closed or has fewer than 4 points"); bad = True; break
        for x, y, *_ in _points(g["coordinates"]):
            if not (BBOX[0] <= x <= BBOX[2] and BBOX[1] <= y <= BBOX[3]):
                errors.append(f"{tag} ({name}): coordinate ({x}, {y}) is outside Bengaluru; wrong CRS or swapped lat/lon?"); bad = True; break
        if bad: continue
        ward = p.get(ward_field) if ward_field else None
        try: ward = int(ward) if ward not in (None, "") else None
        except ValueError: warnings.append(f"{tag} ({name}): ward number '{ward}' is not an integer"); ward = None
        aid = str(p[id_field]).strip() if id_field and p.get(id_field) not in (None, "") else (f"w{ward:03d}" if ward else slug(name))
        if aid in seen:
            errors.append(f"{tag} ({name}): duplicate area_id '{aid}'"); continue
        seen.add(aid)
        props = {"area_id": aid, "name": name, "ward_no": ward}
        key = str(ward) if pop_key == "ward_no" else aid
        row = pops.get(key)
        if row:
            props["population"] = int(float(row["population"]))
            if row.get("female_population"): props["female_population"] = int(float(row["female_population"]))
            if row.get("population_year"): props["population_year"] = int(row["population_year"])
        else:
            warnings.append(f"{tag} ({name}): no population row; this area will be UNKNOWN")
        out.append({"type": "Feature", "properties": props, "geometry": g})
    if not out and not errors:
        errors.append("no features found")
    return {"type": "FeatureCollection", "synthetic": False, "features": out}, errors, warnings


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True); ap.add_argument("--out", default="data/raw/areas.geojson")
    ap.add_argument("--name-field", required=True); ap.add_argument("--id-field"); ap.add_argument("--ward-field")
    ap.add_argument("--population"); ap.add_argument("--pop-key", default="ward_no")
    a = ap.parse_args()
    pop = list(csv.DictReader(open(a.population, encoding="utf-8"))) if a.population else None
    gj, errs, warns = import_boundaries(json.load(open(a.inp, encoding="utf-8")), a.name_field, a.id_field, a.ward_field, pop, a.pop_key)
    for w in warns[:30]: print("warning:", w)
    for e in errs[:30]: print("ERROR:", e)
    if errs: sys.exit(1)
    json.dump(gj, open(a.out, "w")); print(f"wrote {len(gj['features'])} areas to {a.out} ({len(warns)} warnings)")


if __name__ == "__main__":
    main()
