"""Loads areas and scores from data/processed/atlas.json into the PostGIS schema (data/schema.sql).
UNTESTED against a live database: written without access to PostgreSQL. Review before relying on it.
  pip install "psycopg[binary]" ; DATABASE_URL=postgresql://user:pw@host/db python scripts/load_postgis.py
Scores are append-only: every run creates a new score_run; nothing is overwritten."""
import json, os, sys
import psycopg

atlas = json.load(open(sys.argv[1] if len(sys.argv) > 1 else "data/processed/atlas.json"))
with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
    cur.execute("INSERT INTO boundary_version(label) VALUES (%s) RETURNING id", (atlas["meta"]["generated_at"],))
    vid = cur.fetchone()[0]
    for s in atlas["sources"]:
        cur.execute("""INSERT INTO source(id,name,publisher,url,licence,resolution,published)
                       VALUES (%s,%s,%s,%s,%s,%s,NULLIF(%s,'')::date) ON CONFLICT (id) DO NOTHING""",
                    (s["id"], s["name"], s.get("publisher", ""), s.get("url"), s.get("licence"), s["resolution"], s.get("published", "")))
    cur.execute("INSERT INTO score_run(method_version, config) VALUES (%s, %s) RETURNING id",
                (atlas["meta"]["method_version"], json.dumps(atlas["meta"]["config"])))
    run = cur.fetchone()[0]
    for a in atlas["areas"]:
        geom = json.dumps(a["geometry"])
        cur.execute("""INSERT INTO area(area_id,version_id,name,ward_no,population,geom)
                       VALUES (%s,%s,%s,%s,%s, ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s),4326)))""",
                    (a["area_id"], vid, a["name"], a["ward_no"], a["population"], geom))
        for layer, r in a["layers"].items():
            cur.execute("""INSERT INTO area_score(run_id,area_id,layer,zone,score,confidence,confidence_value,coverage,stability,latest_data,explanation)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,NULLIF(%s,'')::date,%s)""",
                        (run, a["area_id"], layer, r["zone"], r["score"], r["confidence"], r["confidence_value"],
                         r["coverage"], r["stability"], r["latest_data"] or "", r["explanation"]))
print("loaded run", run)
