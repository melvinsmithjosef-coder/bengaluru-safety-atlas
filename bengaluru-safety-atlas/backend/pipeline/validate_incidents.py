"""Check an incidents CSV before running the pipeline.
  python -m pipeline.validate_incidents --areas data/raw/areas.geojson --incidents data/raw/incidents.csv \
      --sources data/raw/sources.json [--crosswalk data/raw/crosswalk.csv]
Exit code 1 if there are errors. Warnings are things to look at, not blockers."""
from __future__ import annotations
import argparse, csv, json, re, sys
from collections import Counter
from datetime import date
from pathlib import Path

COLS = ["unit_id", "resolution", "layer", "category", "year", "count", "source_id", "published"]
CATS = json.loads((Path(__file__).resolve().parents[1] / "data" / "categories.json").read_text())


def validate(areas_gj, rows, sources, crosswalk=None):
    errors, warnings = [], []
    area_ids = {f["properties"]["area_id"] for f in areas_gj["features"]}
    xw_units = {r["unit_id"] for r in (crosswalk or [])}
    src_ids = {s["id"] for s in sources}
    if rows and not set(COLS) <= set(rows[0]):
        return [f"missing columns: {sorted(set(COLS) - set(rows[0]))}"], warnings, {}
    seen, stats = Counter(), Counter()
    for n, r in enumerate(rows, start=2):
        tag = f"line {n}"
        layer, res, cat = r["layer"], r["resolution"], r["category"]
        if layer not in ("crime", "women", "road"): errors.append(f"{tag}: unknown layer '{layer}'"); continue
        if res not in ("ward", "police_station"): errors.append(f"{tag}: resolution '{res}' cannot be mapped (use ward or police_station)"); continue
        try:
            y, c = int(r["year"]), float(r["count"])
            if c < 0 or c != int(c): raise ValueError
            if not 1990 <= y <= date.today().year: raise ValueError
        except ValueError:
            errors.append(f"{tag}: year/count invalid (count must be a non-negative whole number)"); continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["published"] or ""): errors.append(f"{tag}: published must be YYYY-MM-DD")
        if r["source_id"] not in src_ids: errors.append(f"{tag}: source_id '{r['source_id']}' is not in sources.json")
        if res == "ward" and r["unit_id"] not in area_ids: errors.append(f"{tag}: ward '{r['unit_id']}' is not in areas.geojson")
        if res == "police_station" and r["unit_id"] not in xw_units: errors.append(f"{tag}: station '{r['unit_id']}' is not in the crosswalk")
        if cat == "pocso" and res == "ward": errors.append(f"{tag}: POCSO counts must be police-station level or coarser (re-identification risk)")
        if cat not in CATS[layer]: warnings.append(f"{tag}: category '{cat}' is not in data/categories.json for layer '{layer}'" + (" (will be weighted 1.0)" if layer == "road" else ""))
        key = (r["unit_id"], layer, cat, y, r["source_id"])
        if seen[key]: errors.append(f"{tag}: duplicate of an earlier row (same unit, layer, category, year, source)")
        seen[key] += 1
        stats[(layer, res)] += 1
    years = {int(r["year"]) for r in rows if r["year"].isdigit()}
    if years and min(years) < 2024 <= max(years):
        warnings.append("series spans 1 July 2024 (IPC -> BNS): check that old and new section codes were mapped to the same category names")
    return errors, warnings, {f"{k[0]}/{k[1]}": v for k, v in stats.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--areas", required=True); ap.add_argument("--incidents", required=True)
    ap.add_argument("--sources", required=True); ap.add_argument("--crosswalk")
    a = ap.parse_args()
    rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))
    errs, warns, stats = validate(json.load(open(a.areas)), rd(a.incidents), json.load(open(a.sources)), rd(a.crosswalk) if a.crosswalk else None)
    print("rows per layer/resolution:", dict(stats))
    for w in warns[:40]: print("warning:", w)
    for e in errs[:40]: print("ERROR:", e)
    print(f"{len(errs)} errors, {len(warns)} warnings"); sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
