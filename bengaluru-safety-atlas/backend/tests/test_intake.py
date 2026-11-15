from pipeline.import_boundaries import import_boundaries
from pipeline.build_crosswalk import build_crosswalk
from pipeline.validate_incidents import validate


def sq(x, y, s=0.02):
    return {"type": "Polygon", "coordinates": [[[x, y], [x + s, y], [x + s, y + s], [x, y + s], [x, y]]]}


def feat(name, ward, geom):
    return {"type": "Feature", "properties": {"N": name, "W": ward}, "geometry": geom}


def test_import_joins_population_and_flags_problems():
    gj = {"features": [feat("Alpha", 1, sq(77.5, 12.9)), feat("Beta", 2, sq(77.52, 12.9)),
                       feat("Far", 3, sq(10.0, 10.0)), feat("Dup", 1, sq(77.6, 12.9))]}
    pop = [{"ward_no": "1", "population": "40000", "female_population": "19000", "population_year": "2011"}]
    out, errs, warns = import_boundaries(gj, "N", ward_field="W", pop_rows=pop)
    ids = [f["properties"]["area_id"] for f in out["features"]]
    assert ids == ["w001", "w002"]
    assert out["features"][0]["properties"]["population"] == 40000
    assert any("outside Bengaluru" in e for e in errs) and any("duplicate" in e for e in errs)
    assert any("no population" in w for w in warns)


def test_crosswalk_area_and_population_weighting():
    areas = {"features": [
        {"properties": {"area_id": "A", "population": 90000}, "geometry": sq(77.50, 12.90)},
        {"properties": {"area_id": "B", "population": 10000}, "geometry": sq(77.52, 12.90)}]}
    unit = {"features": [{"properties": {"PS": "station-1"}, "geometry": sq(77.51, 12.90)}]}  # half in A, half in B
    rows, _ = build_crosswalk(unit, areas, "PS", "area")
    s = {r["area_id"]: float(r["share"]) for r in rows}
    assert abs(s["A"] - 0.5) < 1e-3 and abs(sum(s.values()) - 1) < 1e-6
    rows, _ = build_crosswalk(unit, areas, "PS", "population")
    s = {r["area_id"]: float(r["share"]) for r in rows}
    assert abs(s["A"] - 0.9) < 1e-3


def test_crosswalk_warns_when_unit_outside_wards():
    areas = {"features": [{"properties": {"area_id": "A", "population": 1}, "geometry": sq(77.50, 12.90)}]}
    unit = {"features": [{"properties": {"PS": "x"}, "geometry": sq(77.50, 12.90, 0.06)}]}
    _, w = build_crosswalk(unit, areas, "PS")
    assert any("lies inside the ward set" in m for m in w)


def row(**k):
    base = dict(unit_id="w001", resolution="ward", layer="crime", category="theft", year="2023", count="4", source_id="s", published="2024-05-01")
    return {**base, **k}


def test_validator_catches_bad_rows():
    areas = {"features": [{"properties": {"area_id": "w001"}}]}
    rows = [row(), row(), row(resolution="city"), row(unit_id="w999"), row(count="-1"),
            row(layer="women", category="pocso", year="2022"), row(category="mystery", year="2025"), row(source_id="zzz")]
    errs, warns, _ = validate(areas, rows, [{"id": "s"}])
    text = " ".join(errs)
    for needle in ("duplicate", "cannot be mapped", "w999", "invalid", "POCSO", "zzz"):
        assert needle in text
    assert any("mystery" in w for w in warns) and any("IPC -> BNS" in w for w in warns)


def test_validator_accepts_clean_data():
    areas = {"features": [{"properties": {"area_id": "w001"}}]}
    errs, warns, stats = validate(areas, [row()], [{"id": "s"}])
    assert errs == [] and stats == {"crime/ward": 1}


def test_end_to_end_police_station_data_is_apportioned_and_flagged():
    from datetime import date
    from pipeline.run import build
    wards = [{"properties": {"area_id": f"w{r}{c}", "name": f"W{r}{c}", "population": 40000 + 5000 * c},
              "geometry": sq(77.50 + c * 0.02, 12.90 + r * 0.02)} for r in range(3) for c in range(4)]
    areas = {"features": wards}
    stations = {"features": [{"properties": {"PS": f"PS{r}"}, "geometry": {"type": "Polygon", "coordinates": [[
        [77.50, 12.90 + r * 0.02], [77.58, 12.90 + r * 0.02], [77.58, 12.92 + r * 0.02], [77.50, 12.92 + r * 0.02], [77.50, 12.90 + r * 0.02]]]}}
        for r in range(3)]}
    xw, _ = build_crosswalk(stations, areas, "PS", "population")
    rows = [dict(unit_id=f"PS{r}", resolution="police_station", layer=l, category=cat, year=str(y),
                 count=str(60 * (r + 1)), source_id="s", published="2025-03-01")
            for r in range(3) for l, cat in (("crime", "theft"), ("women", "stalking"), ("road", "minor")) for y in (2022, 2023, 2024)]
    assert validate(areas, rows, [{"id": "s"}], xw)[0] == []
    atlas, rep = build(areas and {"features": [dict(w, properties=dict(w["properties"])) for w in wards]}, rows, [{"id": "s"}], xw, date(2026, 1, 1))
    z = {a["area_id"]: a["layers"]["overall"] for a in atlas["areas"]}
    assert all(v["zone"] != "grey" for v in z.values())
    assert z["w20"]["zone"] == "red" or z["w21"]["zone"] == "red"          # station 2 has the highest counts
    assert all(v["confidence"] != "high" for v in z.values())              # apportioned data caps confidence
