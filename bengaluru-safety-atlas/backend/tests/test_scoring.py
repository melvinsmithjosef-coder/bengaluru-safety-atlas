from datetime import date
from app.scoring import LayerInput, compute_layer, compute_overall
from pipeline.run import build

TODAY = date(2026, 11, 15)


def mk(i, count, exp=0.5, yrs=3, latest=2025, appo=0.0):
    return LayerInput(f"a{i}", f"A{i}", count, exp, yrs, 3, latest, "2025-12-31", appo, {"x": count})


def test_higher_rate_ranks_higher_and_red():
    r = compute_layer([mk(i, 5 + i * 10) for i in range(10)], TODAY)
    assert r["a9"]["score"] > r["a0"]["score"]
    assert r["a9"]["zone"] == "red"


def test_no_data_is_grey_not_green():
    inputs = [mk(i, 20 + i) for i in range(9)] + [LayerInput("z", "Z", 0, 0.5, 0, 3)]
    assert compute_layer(inputs, TODAY)["z"]["zone"] == "grey"


def test_low_confidence_cannot_be_green():
    inputs = [mk(i, 50 + i) for i in range(9)] + [mk(99, 0, exp=0.01, yrs=2, latest=2021)]
    r = compute_layer(inputs, TODAY)["a99"]
    assert r["zone"] in ("yellow", "red") and r["confidence"] == "low"


def test_too_few_areas_all_grey():
    r = compute_layer([mk(i, 10) for i in range(3)], TODAY)
    assert all(v["zone"] == "grey" for v in r.values())


def test_apportioning_lowers_confidence():
    base = [mk(i, 10 + i) for i in range(10)]
    a = compute_layer(base, TODAY)["a5"]["confidence_value"]
    base[5] = mk(5, 15, appo=1.0)
    assert compute_layer(base, TODAY)["a5"]["confidence_value"] < a


def test_overall_needs_two_layers_and_reports_stability():
    names = {f"a{i}": f"A{i}" for i in range(10)}
    L = {"crime": compute_layer([mk(i, 5 + i * 3) for i in range(10)], TODAY),
         "women": compute_layer([mk(i, 2 + i * 2) for i in range(10)], TODAY),
         "road": compute_layer([LayerInput(f"a{i}", f"A{i}", 0, 0.5, 0, 3) for i in range(10)], TODAY)}
    o = compute_overall(L, names, TODAY)
    assert o["a9"]["zone"] == "red" and 0 <= o["a9"]["stability"] <= 1
    L.pop("women")
    assert all(v["zone"] == "grey" for v in compute_overall(L, names, TODAY).values())


def test_pipeline_rejects_city_level_and_never_spreads_it():
    gj = {"features": [{"properties": {"area_id": f"w{i}", "name": f"W{i}", "population": 50000},
                        "geometry": {"type": "Polygon", "coordinates": []}} for i in range(9)]}
    rows = [{"unit_id": "Bengaluru", "resolution": "city", "layer": "crime", "category": "theft",
             "year": "2024", "count": "9999", "source_id": "s", "published": "2025-01-01"}]
    atlas, rep = build(gj, rows, [], None, TODAY)
    assert len(rep["rejected"]) == 1
    assert all(a["layers"]["overall"]["zone"] == "grey" for a in atlas["areas"])
