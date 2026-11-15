-- PostgreSQL 15+ / PostGIS 3. Not yet wired to the API (the API reads the processed file); see docs/README.
CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE source (
  id text PRIMARY KEY, name text NOT NULL, publisher text NOT NULL, url text,
  licence text, resolution text NOT NULL, published date, retrieved_at timestamptz DEFAULT now()
);

CREATE TABLE boundary_version (
  id serial PRIMARY KEY, label text NOT NULL, valid_from date, valid_to date, source_id text REFERENCES source(id)
);

CREATE TABLE area (
  area_id text, version_id int REFERENCES boundary_version(id), name text NOT NULL, ward_no int,
  population int, female_population int, population_year int,
  geom geometry(MultiPolygon, 4326) NOT NULL,
  PRIMARY KEY (area_id, version_id)
);
CREATE INDEX area_geom_gix ON area USING gist (geom);

CREATE TABLE police_station (unit_id text PRIMARY KEY, name text, geom geometry(MultiPolygon, 4326));
CREATE TABLE crosswalk (unit_id text REFERENCES police_station, area_id text, version_id int, share numeric CHECK (share BETWEEN 0 AND 1));

-- Append-only: corrections are new rows with a later ingest_id, never UPDATE/DELETE.
CREATE TABLE ingest (id serial PRIMARY KEY, source_id text REFERENCES source(id), loaded_at timestamptz DEFAULT now(), file_sha256 text);
CREATE TABLE incident_count (
  ingest_id int REFERENCES ingest(id), unit_id text NOT NULL,
  resolution text NOT NULL CHECK (resolution IN ('ward','police_station')),
  layer text NOT NULL CHECK (layer IN ('crime','women','road')),
  category text NOT NULL, year int NOT NULL, count numeric NOT NULL CHECK (count >= 0),
  published date
);

CREATE TABLE score_run (id serial PRIMARY KEY, method_version text, config jsonb, created_at timestamptz DEFAULT now());
CREATE TABLE area_score (
  run_id int REFERENCES score_run(id), area_id text, layer text, zone text CHECK (zone IN ('red','yellow','green','grey')),
  score numeric, confidence text, confidence_value numeric, coverage numeric, stability numeric,
  latest_data date, explanation text, PRIMARY KEY (run_id, area_id, layer)
);

CREATE TABLE infrastructure_point (
  id bigserial PRIMARY KEY, kind text NOT NULL, name text, geom geometry(Point, 4326), source_id text REFERENCES source(id)
);
CREATE INDEX infra_geom_gix ON infrastructure_point USING gist (geom);
