# Testing

## Automated (backend) — 21 tests, `cd backend && pytest`
| File | Covers |
|---|---|
| `test_scoring.py` | rank order, red/green rules, no data -> grey, low confidence can't be green, too few areas -> grey, apportioned counts lower confidence, overall needs two layers, city rows never spread |
| `test_api.py` | pipeline -> API round trip, history snapshots don't use later years, periods/compare/year endpoints and 400s |
| `test_intake.py` | boundary import (CRS/bbox, duplicates, population join), crosswalk shares (area and population weighting), validator rules, end-to-end police-station data |
| `test_overlays.py` | Overpass parsing, per-ward infrastructure counts, hotspot validation (personal columns refused), bounding-box API |
| `test_hardening.py` | ETag/304, gzip, rate limit (429), health check never limited |

## Not automated
The Android app has no automated tests and has never been compiled. The PostGIS loader, Overpass download, Docker/Caddy setup and the GitHub workflow have never been run.

## Manual checklist before you rely on a build
1. Fresh install on a phone and on emulators for API 26, 30 and 34: launches, map shows, no crash on rotation.
2. Server off: the app shows saved data with the offline banner, or a clear error with Retry if nothing was ever saved.
3. Deny location: the app still works; the button asks again. Allow: the map moves to you.
4. Each layer chip and each year chip changes the colours; the legend, area panel and Analytics agree with each other.
5. Tap a ward: the panel shows zone, explanation, confidence, coverage, data date. A grey ward says UNKNOWN and gives no classification.
6. Overlays: each switch draws or removes its layer; infrastructure only appears when zoomed in.
7. Sources screen lists every dataset used, with licence and date. Demo data shows the "not real" banner.

## Geographic accuracy (do this with real data)
- Overlay your ward polygons on the satellite map and check 10 wards against an official ward map.
- Crosswalk: shares for each station sum to 1; open `crosswalk.csv` and spot-check three stations against their jurisdiction map.
- Pick one ward and recompute its rate by hand from the CSV; it should match `rate_per_100k` once shrinkage is accounted for.
- Read the warnings from `validate_incidents` and `build_crosswalk`; unexplained ones mean the inputs aren't ready.
- Look at how many wards are grey. That number is your real coverage.
