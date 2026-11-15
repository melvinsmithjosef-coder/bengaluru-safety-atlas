"""Validate police-station boundaries -> data/processed/stations.geojson (display only).
  python -m pipeline.import_stations --in stations.geojson --name-field PS_NAME"""
import argparse, json, sys
from pipeline.import_boundaries import import_boundaries

ap = argparse.ArgumentParser(); ap.add_argument("--in", dest="inp", required=True); ap.add_argument("--name-field", required=True)
ap.add_argument("--out", default="data/processed/stations.geojson"); a = ap.parse_args()
gj, errs, warns = import_boundaries(json.load(open(a.inp, encoding="utf-8")), a.name_field, id_field=a.name_field)
for e in errs[:30]: print("ERROR:", e)
if errs: sys.exit(1)
for f in gj["features"]: f["properties"] = {"name": f["properties"]["name"]}
json.dump(gj, open(a.out, "w")); print(f"wrote {len(gj['features'])} stations")
