"""Validate aggregated road-accident hotspots -> data/processed/hotspots.json.

hotspots.csv columns: label,lat,lng,year,fatal,grievous,minor,source_id,published
  One row per junction/road segment per year, as published by the source. Only use rows where the SOURCE gives a
  location; never geocode guesses. Personal or case-level columns are refused.
"""
from __future__ import annotations
import argparse, csv, json, re, sys
from datetime import date
from app.scoring import DEFAULT_CFG
from pipeline.import_boundaries import BBOX

REQUIRED = ["label", "lat", "lng", "year", "fatal", "grievous", "minor", "source_id", "published"]
PERSONAL = {"name", "age", "gender", "sex", "victim", "vehicle", "vehicle_no", "registration", "phone", "address", "time", "timestamp", "date", "fir_no", "fir"}


def build_hotspots(rows, sources):
    errors, warnings, out = [], [], []
    if not rows: return out, ["no rows"], warnings
    cols = set(rows[0])
    if cols & PERSONAL: return out, [f"personal or case-level columns are not accepted: {sorted(cols & PERSONAL)}"], warnings
    if not set(REQUIRED) <= cols: return out, [f"missing columns: {sorted(set(REQUIRED) - cols)}"], warnings
    src = {s["id"] for s in sources}; sev = DEFAULT_CFG["severity"]["road"]
    for n, r in enumerate(rows, start=2):
        try:
            lat, lng, y = float(r["lat"]), float(r["lng"]), int(r["year"])
            f, g, m = (int(r[k]) for k in ("fatal", "grievous", "minor"))
            if min(f, g, m) < 0 or f + g + m == 0: raise ValueError("counts must be non-negative and not all zero")
            if not (BBOX[0] <= lng <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]): raise ValueError("coordinates outside Bengaluru")
            if not 1990 <= y <= date.today().year: raise ValueError("year out of range")
            if r["source_id"] not in src: raise ValueError(f"source_id '{r['source_id']}' not in sources.json")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["published"]): raise ValueError("published must be YYYY-MM-DD")
        except ValueError as e:
            errors.append(f"line {n}: {e}"); continue
        out.append({"label": r["label"].strip(), "lat": round(lat, 6), "lng": round(lng, 6), "year": y, "fatal": f, "grievous": g,
                    "minor": m, "weight": round(f * sev["fatal"] + g * sev["grievous"] + m * sev["minor"], 2), "source_id": r["source_id"]})
    return out, errors, warnings


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--hotspots", required=True); ap.add_argument("--sources", required=True)
    ap.add_argument("--out", default="data/processed/hotspots.json")
    a = ap.parse_args()
    srcs = json.load(open(a.sources))
    out, errs, warns = build_hotspots(list(csv.DictReader(open(a.hotspots, encoding="utf-8"))), srcs)
    for e in errs[:30]: print("ERROR:", e)
    if errs: sys.exit(1)
    used = {h["source_id"] for h in out}
    json.dump({"hotspots": out, "sources": [s for s in srcs if s["id"] in used]}, open(a.out, "w"))
    print(f"wrote {len(out)} hotspots")


if __name__ == "__main__":
    main()
