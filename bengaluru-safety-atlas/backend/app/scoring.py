"""Explainable area scoring. Pure Python, no third-party dependencies.

Method (v0.1), per layer (crime / women / road):
  1. Annual weighted incident count per area, averaged over the years actually present
     inside the reporting window.
  2. Divide by exposure (population in units of 100k; female population for the women layer
     when supplied).
  3. Shrink each rate toward the city-wide rate (Gamma-Poisson / empirical-Bayes style) so that
     small areas with a handful of incidents don't jump to the top or bottom of the ranking.
  4. Rank areas by shrunk rate (mid-rank percentile).
  5. Zone: >= red_pct -> RED; < green_pct -> GREEN only if confidence is not LOW; else YELLOW.
     No usable data -> GREY (shown as UNKNOWN). Few reports never imply GREEN by themselves.
  6. Confidence = coverage (years present), freshness, and sample stability, reduced if counts
     were apportioned from coarser units.
  7. Sensitivity: the layer is recomputed under 9 scenarios (prior strength x threshold shifts);
     `stability` is the share of scenarios that give the same zone.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from datetime import date

METHOD_VERSION = "0.1.0"

DEFAULT_CFG = {
    "layer_weights": {"crime": 0.35, "women": 0.35, "road": 0.30},
    "red_pct": 75.0,
    "green_pct": 35.0,
    "min_areas": 8,        # need this many areas with usable data before ranking at all
    "min_coverage": 0.5,   # share of the reporting window that must be present
    "prior_exposure": 0.5, # shrinkage strength, in units of 100k population
    "window_years": 3,
    "severity": {"road": {"fatal": 1.0, "grievous": 0.5, "minor": 0.2}},
}


@dataclass
class LayerInput:
    area_id: str
    name: str
    count_per_year: float = 0.0
    exposure: float = 0.0            # in 100k
    years_present: int = 0
    window_years: int = 3
    latest_year: int | None = None
    latest_published: str | None = None
    apportioned_share: float = 0.0   # share of the count that came from coarser units
    categories: dict = field(default_factory=dict)


def percentile_ranks(vals: dict[str, float]) -> dict[str, float]:
    srt = sorted(vals.values())
    n = len(srt)
    return {
        k: 100.0 * (bisect_left(srt, v) + 0.5 * (bisect_right(srt, v) - bisect_left(srt, v))) / n
        for k, v in vals.items()
    }


def level(c: float) -> str:
    return "high" if c >= 0.7 else "medium" if c >= 0.45 else "low"


def zone_for(pct: float, conf_level: str, cfg: dict) -> str:
    if pct >= cfg["red_pct"]:
        return "red"
    if pct < cfg["green_pct"] and conf_level != "low":
        return "green"
    return "yellow"


def _grey(i: LayerInput, reason: str) -> dict:
    return {
        "zone": "grey", "score": None, "confidence": "none", "confidence_value": None,
        "coverage": round(i.years_present / i.window_years, 2) if i.window_years else 0.0,
        "latest_data": i.latest_published, "stability": None,
        "explanation": f"UNKNOWN. {reason} No safety classification is given.",
        "rate_per_100k": None, "indicators": [],
    }


def _confidence(i: LayerInput, expected: float, today: date) -> tuple[float, float]:
    coverage = i.years_present / i.window_years
    age = max(0, today.year - 1 - (i.latest_year or 0))
    fresh = max(0.0, 1 - age / 4)
    stab = expected / (expected + 5)
    c = (0.4 * coverage + 0.3 * fresh + 0.3 * stab) * (1 - 0.3 * i.apportioned_share)
    return coverage, c


def _compute_layer(inputs, today, cfg):
    ok, res = [], {}
    for i in inputs:
        if i.exposure <= 0:
            res[i.area_id] = _grey(i, "No population/exposure figure is available for this area.")
        elif i.years_present == 0:
            res[i.area_id] = _grey(i, "No incident data at a usable geographic resolution.")
        elif i.years_present / i.window_years < cfg["min_coverage"]:
            res[i.area_id] = _grey(i, f"Only {i.years_present} of {i.window_years} reporting years are available.")
        else:
            ok.append(i)
    if len(ok) < cfg["min_areas"]:
        for i in ok:
            res[i.area_id] = _grey(i, f"Fewer than {cfg['min_areas']} areas have usable data, so areas cannot be compared.")
        return res
    city = sum(i.count_per_year for i in ok) / sum(i.exposure for i in ok)
    b = cfg["prior_exposure"]
    shrunk = {i.area_id: (i.count_per_year + city * b) / (i.exposure + b) for i in ok}
    pct = percentile_ranks(shrunk)
    for i in ok:
        cov, c = _confidence(i, i.exposure * city, today)
        lv = level(c)
        z = zone_for(pct[i.area_id], lv, cfg)
        note = ""
        if z == "yellow" and pct[i.area_id] < cfg["green_pct"]:
            note = " Rated lower than most areas, but data confidence is too low to call it green."
        top = sorted(i.categories.items(), key=lambda kv: -kv[1])[:5]
        res[i.area_id] = {
            "zone": z, "score": round(pct[i.area_id], 1), "confidence": lv,
            "confidence_value": round(c, 2), "coverage": round(cov, 2),
            "latest_data": i.latest_published, "stability": None,
            "rate_per_100k": round(shrunk[i.area_id], 1),
            "city_rate_per_100k": round(city, 1),
            "indicators": [{"label": k, "value": round(v, 1)} for k, v in top],
            "explanation": (
                f"{z.upper()}. Adjusted annual rate {shrunk[i.area_id]:.1f} per 100k vs city {city:.1f}; "
                f"higher than {pct[i.area_id]:.0f}% of areas with data. Data covers {i.years_present} of "
                f"{i.window_years} years (latest {i.latest_year}). Confidence {lv}.{note}"
            ),
        }
    return res


def compute_layer(inputs: list[LayerInput], today: date, cfg: dict | None = None) -> dict:
    cfg = cfg or DEFAULT_CFG
    base = _compute_layer(inputs, today, cfg)
    scen = []
    for pe in (0.25, 0.5, 1.0):
        for shift in (-5.0, 0.0, 5.0):
            c2 = dict(cfg, prior_exposure=pe, red_pct=cfg["red_pct"] + shift, green_pct=cfg["green_pct"] + shift)
            scen.append(_compute_layer(inputs, today, c2))
    for aid, r in base.items():
        if r["zone"] != "grey":
            r["stability"] = round(sum(s[aid]["zone"] == r["zone"] for s in scen) / len(scen), 2)
    return base


def _overall_once(layers: dict, weights: dict, cfg: dict) -> dict:
    ids = set().union(*[set(v) for v in layers.values()])
    comp = {}
    for aid in ids:
        av = [(l, layers[l][aid]) for l in layers if aid in layers[l] and layers[l][aid]["zone"] != "grey"]
        if len(av) < 2:
            continue
        w = sum(weights[l] for l, _ in av)
        comp[aid] = {
            "score": sum(weights[l] * r["score"] for l, r in av) / w,
            "conf": sum(weights[l] * r["confidence_value"] for l, r in av) / w * (w / sum(weights.values())),
            "coverage": w / sum(weights.values()),
            "layers": [l for l, _ in av],
        }
    if len(comp) < cfg["min_areas"]:
        return {}
    pct = percentile_ranks({a: c["score"] for a, c in comp.items()})
    out = {}
    for a, c in comp.items():
        lv = level(c["conf"])
        out[a] = dict(c, pct=pct[a], level=lv, zone=zone_for(pct[a], lv, cfg))
    return out


def compute_overall(layers: dict, names: dict, today: date, cfg: dict | None = None) -> dict:
    """Combine the per-layer results. Needs at least two scored layers per area."""
    cfg = cfg or DEFAULT_CFG
    w = {l: cfg["layer_weights"][l] for l in layers}
    base = _overall_once(layers, w, cfg)
    scen = []
    variants = [w, {l: 1.0 for l in w}] + [dict(w, **{l: w[l] * 0.5}) for l in w]
    for wv in variants:
        for shift in (-5.0, 0.0, 5.0):
            scen.append(_overall_once(layers, wv, dict(cfg, red_pct=cfg["red_pct"] + shift, green_pct=cfg["green_pct"] + shift)))
    res = {}
    for aid in names:
        if aid not in base:
            res[aid] = {
                "zone": "grey", "score": None, "confidence": "none", "confidence_value": None,
                "coverage": 0.0, "latest_data": None, "stability": None, "indicators": [],
                "explanation": "UNKNOWN. Fewer than two safety layers have usable data for this area.",
            }
            continue
        b = base[aid]
        stab = sum(1 for s in scen if aid in s and s[aid]["zone"] == b["zone"]) / len(scen)
        dates = [layers[l][aid]["latest_data"] for l in b["layers"] if layers[l][aid]["latest_data"]]
        res[aid] = {
            "zone": b["zone"], "score": round(b["pct"], 1), "confidence": b["level"],
            "confidence_value": round(b["conf"], 2), "coverage": round(b["coverage"], 2),
            "latest_data": min(dates) if dates else None, "stability": round(stab, 2),
            "indicators": [{"label": f"{l} score", "value": layers[l][aid]["score"]} for l in b["layers"]],
            "explanation": (
                f"{b['zone'].upper()}. Combines {', '.join(b['layers'])} (weights "
                f"{', '.join(str(cfg['layer_weights'][l]) for l in b['layers'])}). Ranks higher than "
                f"{b['pct']:.0f}% of areas. Layer coverage {b['coverage']:.0%}; confidence {b['level']}; "
                f"{stab:.0%} of sensitivity scenarios agree."
            ),
        }
    return res
