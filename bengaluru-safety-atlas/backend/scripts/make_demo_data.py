"""Generates SYNTHETIC demo inputs so the pipeline/app can be exercised. NOT real crime data.
Every output is flagged synthetic and the app shows a banner for it."""
import csv, json, random
from pathlib import Path

random.seed(7)
raw = Path("data/raw"); raw.mkdir(parents=True, exist_ok=True)
feats = []
for r in range(3):
    for c in range(4):
        n = r * 4 + c + 1
        x, y = 77.56 + c * 0.02, 12.90 + r * 0.02
        feats.append({"type": "Feature", "properties": {
            "area_id": f"demo-{n:02d}", "name": f"Demo area {n}", "ward_no": n,
            "population": random.randint(25000, 90000), "infrastructure": {"bus_stops": random.randint(3, 25)}},
            "geometry": {"type": "Polygon", "coordinates": [[[x, y], [x + .02, y], [x + .02, y + .02], [x, y + .02], [x, y]]]}})
json.dump({"type": "FeatureCollection", "synthetic": True, "features": feats}, open(raw / "areas.geojson", "w"))
rows = []
cats = {"crime": ["theft", "burglary", "assault"], "women": ["stalking", "outraging_modesty", "voyeurism"],
        "road": ["fatal", "grievous", "minor"]}
for f in feats:
    n = f["properties"]["ward_no"]
    for layer, cs in cats.items():
        if n == 12: continue
        years = (2023,) if n == 11 else (2021, 2022, 2023)
        for y in years:
            for cat in cs:
                rows.append([f["properties"]["area_id"], "ward", layer, cat, y, random.randint(0, 12) + (n % 5) * 3, "demo", "2024-06-30"])
rows.append(["Bengaluru", "city", "crime", "theft", 2023, 5000, "demo", "2024-06-30"])  # must be rejected
with open(raw / "incidents.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["unit_id", "resolution", "layer", "category", "year", "count", "source_id", "published"]); w.writerows(rows)
json.dump([{"id": "demo", "name": "SYNTHETIC demo data (not real)", "publisher": "generated locally",
            "url": "", "licence": "n/a", "resolution": "ward", "published": "2024-06-30"}], open(raw / "sources.json", "w"))
print("demo data written")
