"""Transparent planning rules. Financial assumptions remain editable by crop."""

from datetime import date, timedelta
from math import isfinite
from ml.data import CROPS, ROOT
import json
from backend.forecast import forecast
from backend.climate import seasonal_context
from backend.yields import METHOD, district_yield

CROP_MAP = {c["id"]: c for c in CROPS}
COST_BENCHMARKS = json.loads((ROOT / "data/cost_benchmarks.json").read_text(encoding="utf-8"))
WATER = {"Low": 1, "Medium": 2, "High": 3}
WEIGHTS = {"suitability": 0.35, "profit": 0.40, "risk": 0.25}
RISK_WEIGHTS = {
    "volatility": 20,
    "uncertainty": 20,
    "yield_variability": 15,
    "water": 15,
    "investment": 15,
    "loss": 15,
}
EXTENDED_CROPS = json.loads((ROOT / "data/extended_crops.json").read_text(encoding="utf-8"))


def additional_crop_options(profile):
    """Screen candidate crops using broad Telangana contingency-plan rules."""
    month = date.fromisoformat(profile["sowing_date"]).month
    window = (5, 6, 7, 8) if profile["season"] == "Kharif" else (10, 11, 12, 1)
    return [
        {
            "name": name,
            "te": te,
            "seasons": seasons,
            "soils": soils,
            "needs_assured_irrigation": assured,
            "matches": (
                profile["season"] in seasons
                and month in window
                and profile["soil"] in soils
                and (not assured or profile["irrigation"] == "Assured")
                and (profile["season"] != "Rabi" or profile["irrigation"] != "None")
                and (not assured or profile["water"] != "Low")
            ),
        }
        for name, te, seasons, soils, assured in EXTENDED_CROPS
    ]


def validate_profile(p):
    required = [
        "district",
        "market",
        "acres",
        "sowing_date",
        "season",
        "soil",
        "irrigation",
        "water",
        "budget",
        "risk",
    ]
    missing = [x for x in required if x not in p]
    if missing:
        raise ValueError("Missing fields: " + ", ".join(missing))
    if (
        not isinstance(p["district"], str)
        or not isinstance(p["market"], str)
        or not p["district"].strip()
        or not p["market"].strip()
    ):
        raise ValueError("Select a district and market")
    for k, limit in [("acres", 10000), ("budget", 1000000000)]:
        value = float(p[k])
        if not isfinite(value) or value < 0 or value > limit or (k == "acres" and value == 0):
            raise ValueError("Invalid " + k)
        p[k] = value
    sowing = date.fromisoformat(p["sowing_date"])
    if not 1900 <= sowing.year <= date.today().year + 5:
        raise ValueError("Sowing date is outside the supported planning years.")
    for field, allowed in [
        ("season", ["Kharif", "Rabi"]),
        ("soil", ["Loam", "Red", "Black", "Sandy loam", "Clay", "Unknown"]),
        ("irrigation", ["None", "Limited", "Assured"]),
        ("water", WATER),
        ("risk", WATER),
        ("mode", ["synthetic", "observed"]),
    ]:
        if p.get(field, "synthetic" if field == "mode" else None) not in allowed:
            raise ValueError("Invalid " + field)
    if p.get("preferred") and any(c not in CROP_MAP for c in p["preferred"]):
        raise ValueError("Unknown preferred crop")
    for field in ("cost_overrides", "yield_overrides"):
        for crop, value in p.get(field, {}).items():
            if (
                crop not in CROP_MAP
                or not isfinite(float(value))
                or not 0 <= float(value) <= 1000000
            ):
                raise ValueError("Invalid " + field)
    return p


def suitability(crop, p):
    reasons = []
    warnings = []
    score = 100
    eligible = True
    if p["season"] not in crop["seasons"]:
        score -= 55
        warnings.append("Season is outside the crop planning window.")
        eligible = False
    else:
        reasons.append("Crop matches the selected growing season.")
    month = date.fromisoformat(p["sowing_date"]).month
    window = (5, 6, 7, 8) if p["season"] == "Kharif" else (10, 11, 12, 1)
    if month not in window:
        score -= 25
        warnings.append("Sowing month falls outside the broad season window.")
        eligible = False
    if p["soil"] == "Unknown":
        score -= 10
        warnings.append("Soil type is unknown.")
    elif p["soil"] not in crop["soils"]:
        score -= 30
        warnings.append("Soil is less suitable; seek local advice.")
    else:
        reasons.append("Soil type matches the broad crop requirements.")
    if WATER[p["water"]] < crop["water"]:
        score -= 35 if crop["water"] == 3 else 18
        warnings.append("Available water may be insufficient.")
        if crop["water"] == 3 or (
            p["water"] == "Low" and p["irrigation"] == "None" and p["season"] == "Rabi"
        ):
            eligible = False
    else:
        reasons.append("Reported water availability meets the planning category.")
    if crop["water"] == 3 and p["irrigation"] != "Assured":
        score -= 35
        warnings.append("Reliable irrigation is needed for this crop.")
        eligible = False
    if p["season"] == "Rabi" and p["irrigation"] == "None":
        score -= 35
        warnings.append("Dry-season irrigation is unavailable.")
        eligible = False
    climate = seasonal_context(
        p["district"], date.fromisoformat(p["sowing_date"]), crop["duration"]
    )
    temperature = p.get("seasonal_temperature")
    rainfall = p.get("seasonal_rainfall")
    if climate:
        temperature = climate["temperature"] if temperature is None else temperature
        rainfall = climate["rainfall"] if rainfall is None else rainfall
    if (
        temperature is not None
        and not crop["temperature"][0] <= temperature <= crop["temperature"][1]
    ):
        score -= 15
        warnings.append(
            "Reported or historical seasonal temperature is outside the indicative ideal range."
        )
    if rainfall is not None and rainfall < crop["rainfall"][0] and p["irrigation"] == "None":
        score -= 20
        warnings.append(
            "Reported or historical seasonal rainfall may not meet crop water needs without irrigation."
        )
    warnings.append(
        "Temperature and water ranges are indicative; season-long weather and field conditions are unverified."
    )
    return {
        "score": max(0, score),
        "eligible": eligible and score >= 55,
        "reasons": reasons,
        "warnings": warnings,
        "method": "Agronomic screening rules",
        "water": crop["water"],
        "temperature": crop["temperature"],
        "rainfall": crop["rainfall"],
        "climate": climate,
    }


def yield_estimate(crop, p):
    annual = [x * 0.40468564224 / 100 for x in crop["yield_kg_ha"]]
    state_average = sum(annual) / len(annual)
    override = p.get("yield_overrides", {}).get(crop["id"])
    chilli_note = (
        " The state chilli yield product basis is unverified; enter a comparable dry-chilli yield before using observed prices."
        if crop["id"] == "chilli" and override is None
        else ""
    )
    model = district_yield(crop, p, state_average) if override is None else None
    if model:
        return {
            "expected": round(model["expected"], 3),
            "lower": round(model["lower"], 3),
            "upper": round(model["upper"], 3),
            "historical_annual": annual,
            "method": METHOD,
            "variability": model["variability"],
            "district_factor": model["district_factor"],
            "weather_multiplier": model["weather_multiplier"],
            "model": model["model"],
            "warning": (
                f"Range is the 5th–95th percentile of past year-to-year district yield deviations "
                f"(test coverage {model['interval_coverage']:.0%}, test error {model['test_mape']}%). "
                f"District factor ×{model['district_factor']} from {model['factor_years'][0]}–{model['factor_years'][1]} "
                "records, shrunk toward the state average"
                + (" and capped" if model["factor_clipped"] else "")
                + "; post-2016 records cover reorganised, smaller districts."
                + chilli_note
            ),
        }
    expected = float(override) if override is not None else state_average
    return {
        "expected": round(expected, 3),
        "lower": round(expected * 0.75, 3),
        "upper": round(expected * 1.15, 3),
        "historical_annual": annual,
        "method": "Farmer estimate"
        if override is not None
        else "Telangana historical state averages (2023–24 and 2024–25)",
        "variability": abs(annual[0] - annual[1]) / max(annual),
        "warning": "Scenario multipliers are illustrative, not calibrated district yield intervals."
        + chilli_note,
    }


def profit(acres, price, yield_per_acre, cost_per_acre):
    inputs = [float(x) for x in (acres, price, yield_per_acre, cost_per_acre)]
    if any(not isfinite(x) or x < 0 for x in inputs):
        raise ValueError("Financial inputs must be finite and nonnegative")
    acres, price, yield_per_acre, cost_per_acre = inputs
    total_yield = acres * yield_per_acre
    revenue = total_yield * price
    cost = acres * cost_per_acre
    net = revenue - cost
    return {
        k: round(v, 2) if v is not None else None
        for k, v in dict(
            total_yield=total_yield,
            revenue=revenue,
            cost=cost,
            net_profit=net,
            roi=100 * net / cost if cost else None,
            break_even=cost / total_yield if total_yield else None,
            loss=max(0, -net),
        ).items()
    }


def risk_assessment(p, crop, suit, est, fc, finance):
    if not finance or fc.get("price") is None:
        return {
            "score": None,
            "level": "Unknown",
            "factors": {},
            "method": "Heuristic risk; price data unavailable",
        }
    price = fc["price"]
    price_width = (fc["upper"] - fc["lower"]) / (2 * price)
    climate_penalty = (
        0.25
        if any(w.startswith("Reported or historical seasonal") for w in suit["warnings"])
        else 0
    )
    values = {
        "volatility": min(1, (fc["volatility"] if fc["volatility"] is not None else 0.25) / 0.25),
        "uncertainty": min(
            1,
            max(
                price_width / 0.35,
                0.5
                if fc.get("estimate_type") == "historical_reference" or fc.get("reference_market")
                else 0,
            ),
        ),
        "yield_variability": min(1, est["variability"] / 0.35),
        "water": min(
            1,
            (crop["water"] / 3) * 0.5
            + max(0, crop["water"] - WATER[p["water"]]) * 0.5
            + climate_penalty,
        ),
        "investment": min(1, finance["expected"]["cost"] / max(1, p["budget"])),
        "loss": min(1, finance["pessimistic"]["loss"] / max(1, finance["expected"]["cost"])),
    }
    factors = {k: round(values[k] * weight, 1) for k, weight in RISK_WEIGHTS.items()}
    score = round(sum(factors.values()))
    return {
        "score": score,
        "level": "Low" if score < 35 else "Medium" if score < 65 else "High",
        "factors": factors,
        "method": "Weighted heuristic, 0–100 (not probability)",
        "warning": "Future oversupply and seasonal weather risk are unmeasured.",
    }


def plan(profile):
    p = validate_profile(dict(profile))
    crops = []
    for crop in CROPS:
        if p.get("preferred") and crop["id"] not in p["preferred"]:
            continue
        s = suitability(crop, p)
        y = yield_estimate(crop, p)
        harvest = date.fromisoformat(p["sowing_date"]) + timedelta(days=crop["duration"])
        f = forecast(
            crop["id"],
            p["district"],
            p["market"],
            harvest,
            date.fromisoformat(p["sowing_date"]),
            p.get("mode", "synthetic"),
        )
        costs = crop["costs"]
        cost_source = "Synthetic demonstration expense assumption"
        base_cost = sum(costs.values())
        if p.get("mode") == "observed":
            published = COST_BENCHMARKS["crops"][crop["id"]]
            irrigation = "irrigated" if p["irrigation"] == "Assured" else "unirrigated"
            basis = irrigation if irrigation in published else next(iter(published))
            low, high = published[basis]
            base_cost = (low + high) / 2
            cost_source = f"Telangana SLTC 2025–26 crop-credit norm ({basis}, midpoint of ₹{low:,}–₹{high:,}/acre); editable investment proxy"
        cost = float(p.get("cost_overrides", {}).get(crop["id"], base_cost))
        finance = None
        comparable_yield = not (
            p.get("mode") == "observed"
            and crop["id"] == "chilli"
            and crop["id"] not in p.get("yield_overrides", {})
        )
        if not comparable_yield:
            s["warnings"].append(
                "Enter a verified dry-chilli yield before comparing observed-price profitability."
            )
        if f["price"] is not None and comparable_yield:
            finance = {
                "expected": profit(p["acres"], f["price"], y["expected"], cost),
                "pessimistic": profit(p["acres"], f["lower"], y["lower"], cost),
                "optimistic": profit(p["acres"], f["upper"], y["upper"], cost),
            }
        r = risk_assessment(p, crop, s, y, f, finance)
        affordable = cost * p["acres"] <= p["budget"]
        score = None
        if s["eligible"] and finance and affordable and r["score"] is not None:
            roi = finance["expected"]["roi"]
            profitability = max(0, min(100, 50 + (roi or 0) * 0.5))
            risk_weight = {"Low": 0.35, "Medium": 0.25, "High": 0.15}[p["risk"]]
            score = round(
                WEIGHTS["suitability"] * s["score"]
                + (WEIGHTS["profit"] + WEIGHTS["risk"] - risk_weight) * profitability
                + risk_weight * (100 - r["score"]),
                1,
            )
        crops.append(
            {
                "crop": crop["id"],
                "name": crop["name"],
                "te": crop["te"],
                "suitability": s,
                "forecast": f,
                "yield": y,
                "cost_per_acre": cost,
                "cost_breakdown": {
                    k: round(v * cost / sum(costs.values()), 2) for k, v in costs.items()
                },
                "cost_source": "Farmer estimate"
                if crop["id"] in p.get("cost_overrides", {})
                else cost_source,
                "finance": finance,
                "risk": r,
                "affordable": affordable,
                "score": score,
            }
        )
    ranked = sorted(
        [c for c in crops if c["score"] is not None], key=lambda c: c["score"], reverse=True
    )
    return {
        "profile": p,
        "recommendations": ranked[:3],
        "additional_crops": additional_crop_options(p) if p.get("mode") == "observed" else [],
        "crops": crops,
        "provenance": p.get("mode", "synthetic"),
        "allocation": allocate(p, crops),
        "warnings": [
            "Synthetic demonstration prices and default costs."
            if p.get("mode", "synthetic") == "synthetic"
            else "Historical AGMARKNET prices. Default costs use published Telangana 2025–26 crop-credit norms as investment proxies; enter actual cultivation costs for accuracy.",
            "Yield estimates scale Telangana state averages by observed district-season history, unless overridden. No future profit guaranteed.",
        ],
    }


def allocate(p, crops, max_share=0.65):
    eligible = [
        c
        for c in crops
        if c["suitability"]["eligible"]
        and c["finance"]
        and c["risk"]["score"] is not None
        and (p["risk"] != "Low" or c["risk"]["score"] < 65)
    ]
    # 20 discrete land units; fallow is permitted. Cap is rounded downward.
    units = 20
    step = p["acres"] / units
    cap = int(units * max_share)
    best = None

    def visit(index, remaining, allocation, cost, water, net, weighted_risk):
        nonlocal best
        if index == len(eligible):
            objective = net - weighted_risk * {"Low": 0.15, "Medium": 0.08, "High": 0.03}[p["risk"]]
            if best is None or objective > best[0]:
                best = (objective, allocation, cost, water, net)
            return
        c = eligible[index]
        unit_cost = c["cost_per_acre"] * step
        unit_net = c["finance"]["expected"]["net_profit"] / p["acres"] * step
        unit_water = step * c["suitability"]["water"]
        unit_risk = unit_cost * c["risk"]["score"] / 100
        for n in range(min(cap, remaining) + 1):
            nc = cost + n * unit_cost
            nw = water + n * unit_water
            if nc <= p["budget"] + 1e-8 and nw <= p["acres"] * WATER[p["water"]] + 1e-8:
                visit(
                    index + 1,
                    remaining - n,
                    allocation + [(c["crop"], n * step)],
                    nc,
                    nw,
                    net + n * unit_net,
                    weighted_risk + n * unit_risk,
                )

    visit(0, units, [], 0.0, 0.0, 0.0, 0.0)
    _, allocation, cost, water, net = best
    allocated = sum(v for _, v in allocation)
    single = max(
        (c for c in eligible if c["affordable"] and c["suitability"]["water"] <= WATER[p["water"]]),
        key=lambda c: c["finance"]["expected"]["net_profit"],
        default=None,
    )
    return {
        "items": [{"crop": k, "acres": round(v, 4)} for k, v in allocation if v > 0],
        "fallow_acres": round(p["acres"] - allocated, 4),
        "cost": round(cost, 2),
        "net_profit": round(net, 2),
        "water_units": round(water, 2),
        "max_share": max_share,
        "single_crop": None
        if not single
        else {"crop": single["crop"], "net_profit": single["finance"]["expected"]["net_profit"]},
        "method": "5% constrained search; water uses ordinal planning units, not litres; fallow allowed. Diversification cannot eliminate correlated losses.",
    }


def custom_allocation(p, crops, items):
    by_id = {c["crop"]: c for c in crops}
    total = cost = net = water = 0.0
    seen = set()
    for item in items:
        crop = item["crop"]
        acres = float(item["acres"])
        c = by_id.get(crop)
        if (
            crop in seen
            or not c
            or not c["suitability"]["eligible"]
            or not c["finance"]
            or not isfinite(acres)
            or acres < 0
        ):
            raise ValueError("Invalid allocation")
        seen.add(crop)
        total += acres
        cost += acres * c["cost_per_acre"]
        water += acres * c["suitability"]["water"]
        net += acres * c["finance"]["expected"]["net_profit"] / p["acres"]
    return {
        "acres": round(total, 4),
        "cost": round(cost, 2),
        "net_profit": round(net, 2),
        "water_units": round(water, 2),
        "feasible": total <= p["acres"] + 1e-6
        and cost <= p["budget"] + 1e-6
        and water <= p["acres"] * WATER[p["water"]] + 1e-6
        and all(float(i["acres"]) <= 0.65 * p["acres"] + 1e-6 for i in items)
        and all(
            p["risk"] != "Low"
            or by_id[i["crop"]]["risk"]["level"] != "High"
            or float(i["acres"]) == 0
            for i in items
        ),
    }
