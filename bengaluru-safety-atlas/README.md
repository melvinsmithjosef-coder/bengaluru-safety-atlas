# Bengaluru Safety Atlas — milestone 6

Android app (Kotlin, Jetpack Compose, Google Maps) + FastAPI backend that classifies Bengaluru areas
as red / yellow / green / unknown from public data, with an explanation, confidence and sensitivity for every area.

## Status (read this first)
| Part | State |
|---|---|
| Scoring engine, ingestion/validation pipeline, API | Written and **tested** (8 pytest tests pass) |
| PostGIS schema (`backend/data/schema.sql`) | Written, **not yet used by the API** (API reads the pipeline's output file) |
| Android app (map, layers, area panel, analytics, sources, settings) | Written, **never compiled** — no Android SDK in the authoring environment |
| Signed release APK | **Not built.** Build steps below. |
| Real Bengaluru data | **Not loaded.** Only clearly-labelled SYNTHETIC demo data ships. See docs/DATA_INVENTORY.md |
| Historical periods (year chips, change-over-time in the area panel, `/v1/periods`, `/v1/compare`) | Backend **tested** (9 tests); Android side uncompiled |
| Deployment files (Dockerfile, docker-compose + Caddy HTTPS) | Written, **not run** |
| `scripts/load_postgis.py` | Written, **untested** (no PostgreSQL available when authoring) |
| Real-data intake: boundary importer, station→ward crosswalk builder, incident validator, category/legal-code list, RTI template (`docs/DATA_INTAKE.md`) | **Tested** on synthetic geometry (15 tests total); not yet run on real files |
| Overlays: OpenStreetMap infrastructure points (fetch, per-ward counts, bbox API), accident hotspots, police-station boundaries, ward-outline mode, offline fallback banner | Backend **tested** (18 tests total); the Overpass download has **not** been run (no internet access when authoring); Android uncompiled |
| "My location" button now moves the camera; year-to-year compare in Analytics; GitHub Actions build (`docs/BUILD_WITHOUT_ANDROID_STUDIO.md`) | Android uncompiled; workflow never run |
| API hardening (gzip, ETag/304, per-client rate limit, security header), OkHttp HTTP cache, zone outlines that don't rely on colour alone, `docs/PRIVACY.md`, `docs/TESTING.md` | Backend **tested** (21 tests total); Android uncompiled |
| Not done yet | heatmaps, API reading from PostGIS, real data, offline map tiles (Google Maps terms don't allow caching tiles; Mapbox/MapLibre would be needed) |

## Run the backend
```bash
cd backend
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt   # includes shapely for the crosswalk tool
python scripts/make_demo_data.py            # SYNTHETIC demo inputs
python -m pipeline.run --areas data/raw/areas.geojson --incidents data/raw/incidents.csv \
       --sources data/raw/sources.json --out data/processed/atlas.json
uvicorn app.main:app --host 0.0.0.0 --port 8000
pytest
```
Real data: replace the three files in `data/raw/` (formats in `pipeline/run.py` docstring). Rows at city/district
level are rejected by design; police-station rows need a `crosswalk.csv` and are flagged as apportioned.

## API
| Endpoint | Returns |
|---|---|
| `GET /health` | `{"status":"ok"}` |
| `GET /v1/meta` | method version, config, latest data date, synthetic flag, limitations |
| `GET /v1/layers` | `overall, women, crime, road` |
| `GET /v1/periods` | available reporting years |
| `GET /v1/compare?layer=&start=&end=` | per-area zone/score change between two years (areas unknown in either year are omitted) |
| `GET /v1/areas?layer=&year=` | GeoJSON FeatureCollection; properties: area_id, name, ward_no, zone, score, confidence, coverage |
| `GET /v1/areas/{id}` | all layers: zone, score, confidence, coverage, stability, latest_data, rate vs city rate, explanation, indicators; infrastructure |
| `GET /v1/sources` | sources actually used by the current dataset |

## Build the Android app and a signed APK
1. Install Android Studio (Koala or newer), JDK 17, Android SDK 34.
2. Get a Google Maps SDK for Android key (Google Cloud console, enable "Maps SDK for Android", restrict it to package `app.safetyatlas` + your signing SHA-1).
3. Copy `android/local.properties.example` to `android/local.properties`; set `sdk.dir`, `MAPS_API_KEY`, `API_BASE_URL`.
   A phone needs an **https** URL for your deployed backend (release builds block cleartext). Debug builds allow http, e.g. `http://<laptop-LAN-IP>:8000`.
4. Create a signing key once and keep it safe (losing it means you can't update the app):
   `keytool -genkeypair -v -keystore atlas-release.jks -alias atlas -keyalg RSA -keysize 2048 -validity 10000`
   then copy `keystore.properties.example` to `keystore.properties` and fill it in.
5. Open `android/` in Android Studio (it generates the Gradle wrapper), let it sync, then
   `./gradlew assembleRelease` → `app/build/outputs/apk/release/app-release.apk`
   (or Build > Generate Signed App Bundle / APK). Verify: `apksigner verify --verbose app-release.apk`.
6. Install: enable "install unknown apps" for your file manager, copy the APK over, tap it. Or `adb install app-release.apk`.
7. Update: bump `versionCode`/`versionName` in `app/build.gradle.kts`, rebuild with the **same keystore**, install over the old one.

Permissions: INTERNET (load data), ACCESS_FINE/COARSE_LOCATION (optional, shows your position; never sent anywhere).
Expect to fix a few compile errors on the first build — the Kotlin has not been through a compiler.

## Deploy (milestone 2)
`cd backend`, build `data/processed/atlas.json`, edit the domain in `Caddyfile`, then `docker compose up -d --build` on a server
whose DNS A record points at it. Caddy obtains the HTTPS certificate. Check `https://<domain>/health`, then set
`API_BASE_URL=https://<domain>` in `android/local.properties` and rebuild the APK.

## Overlays (milestone 4)
```
python -m pipeline.fetch_osm --out data/raw/infrastructure.geojson         # needs internet; ODbL attribution is added to sources
python -m pipeline.import_stations --in stations.geojson --name-field PS_NAME   # display-only station outlines
python -m pipeline.hotspots --hotspots hotspots.csv --sources data/raw/sources.json   # aggregated junction-level accident rows only
python -m pipeline.run ... --infrastructure data/raw/infrastructure.geojson    # also writes per-ward counts + infrastructure.json
```
Hotspot CSVs with personal or case-level columns (name, age, vehicle number, FIR number, time...) are refused.
