import json
import pickle
import hashlib
from datetime import date
from collections import defaultdict
from statistics import mean, median, pstdev
from functools import lru_cache
import numpy as np

from ml.data import ROOT, load_monthly, month_date, month_index
from ml.train import features, predict


@lru_cache(maxsize=4)
def load_bundle(mode):
    path = ROOT / "models" / f"{mode}.pkl"
    data = ROOT / (
        "data/demo/market_prices.csv" if mode == "synthetic" else "data/processed/observed.csv"
    )
    if not data.exists():
        return None, {}
    series = load_monthly(data)
    if not path.exists():
        return None, series
    with path.open("rb") as file:
        bundle = pickle.load(file)
    if bundle["metadata"].get("sha256") != hashlib.sha256(data.read_bytes()).hexdigest():
        return None, series
    return bundle, series


def metadata():
    return [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((ROOT / "models").glob("*.json"))
        if p.stem in ("synthetic", "observed")
    ]


def yield_metadata():
    path = ROOT / "models/yield_observed.json"
    if not path.exists():
        return None
    meta = json.loads(path.read_text(encoding="utf-8"))
    # Large lookup tables stay server-side.
    return {k: v for k, v in meta.items() if k not in ("climatology", "district_factors")}


@lru_cache(maxsize=1)
def observed_aggregates():
    _, series = load_bundle("observed")
    months = defaultdict(list)
    for (district, market, crop, provenance), values in series.items():
        if provenance != "observed":
            continue
        for month, value in values.items():
            months[(district, crop, month)].append(value)
    districts = defaultdict(dict)
    regional = defaultdict(list)
    for (district, crop, month), values in months.items():
        value = median(values)
        districts[(district, crop)][month] = value
        regional[(crop, month)].append(value)
    region = defaultdict(dict)
    for (crop, month), values in regional.items():
        region[crop][month] = median(values)
    return districts, region


def history_fields(past):
    recent = [past[m] for m in sorted(past)[-12:]]
    return {
        "history": [
            {"date": str(month_date(m)), "price": round(p)} for m, p in sorted(past.items())[-24:]
        ],
        "volatility": round(pstdev(recent) / mean(recent), 3) if len(recent) > 1 else None,
        "as_of": str(month_date(max(past))),
    }


def seasonal_reference(values, cutoff, target):
    """Estimate a harvest-month planning value from actual prior seasons only."""
    past = {m: p for m, p in values.items() if m <= cutoff}
    if not past or max(past) < cutoff - 18 or not 1 <= target - cutoff <= 18:
        return None
    samples = [p for m, p in sorted(past.items()) if m % 12 == target % 12 and m >= cutoff - 60]
    if len(samples) < 3:
        return None
    return past, samples[-5:]


def observed_reference(base, series, crop, district, market, cutoff, target):
    districts, region = observed_aggregates()
    if not any(d == district for d, _ in districts):
        return base
    candidates = [
        (f"{market}, {district}", series.get((district, market, crop, "observed"), {})),
        (f"{district} district markets", districts.get((district, crop), {})),
        ("Five covered Telangana districts", region.get(crop, {})),
    ]
    eligible = []
    for scope, values in candidates:
        reference = seasonal_reference(values, cutoff, target)
        if reference:
            past, samples = reference
            eligible.append((scope, past, samples))
    if not eligible:
        return base
    # Prefer the selected market or district when it is reasonably recent.
    scope, past, samples = next((r for r in eligible if max(r[1]) >= cutoff - 3), eligible[0])
    last = month_date(max(past)).strftime("%b %Y")
    return {
        **base,
        **history_fields(past),
        "price": round(median(samples), 2),
        "lower": round(min(samples), 2),
        "upper": round(max(samples), 2),
        "model": "Historical seasonal median",
        "price_scope": scope,
        "estimate_type": "historical_reference",
        "warning": f"Historical planning estimate from {len(samples)} previous same-month prices in {scope}; latest reported month {last}. Range is observed historical variation, not a prediction interval.",
    }


def model_input(values, cutoff, target, bundle):
    past = {m: p for m, p in values.items() if m <= cutoff}
    if not past or not bundle or not bundle["metadata"]["usable"]:
        return None
    origin = max(past)
    calibration_end = month_index(
        date.fromisoformat(bundle["metadata"]["split"]["validation_targets_through"])
    )
    if not 1 <= target - origin <= 12 or cutoff - origin > 2 or origin < calibration_end:
        return None
    x = features(past, origin, target)
    return (past, origin, x) if x is not None else None


def model_result(base, bundle, inputs, target, warning):
    past, origin, x = inputs
    value = float(predict(bundle["model"], np.array([x]), [past[target - 12]], [past[origin]])[0])
    band = bundle["metadata"]["relative_band"]
    return {
        **base,
        **history_fields(past),
        "price": round(value, 2),
        "lower": round(max(0, value * (1 - band)), 2),
        "upper": round(value * (1 + band), 2),
        "model": bundle["metadata"]["selected"],
        "estimate_type": "model_forecast",
        "warning": warning,
    }


def district_model_reference(base, bundle, series, crop, district, market, cutoff, target):
    """Use an eligible observed market in the same district as an explicit price proxy."""
    candidates = []
    for (d, m, c, provenance), values in series.items():
        if d != district or c != crop or m == market or provenance != "observed":
            continue
        inputs = model_input(values, cutoff, target, bundle)
        if inputs:
            candidates.append((m, inputs))
    if not candidates:
        return None
    # Select by available data, never by the predicted price or profit.
    reference, inputs = min(candidates, key=lambda item: (-item[1][1], -len(item[1][0]), item[0]))
    return model_result(
        {**base, "price_scope": f"{reference}, {district}", "reference_market": True},
        bundle,
        inputs,
        target,
        f"The selected market lacks sufficient recent data. Model forecast uses {reference}, "
        f"{district}, as a reference market; local prices may differ. Empirical interval.",
    )


def forecast(crop, district, market, harvest, as_of, mode="synthetic"):
    bundle, series = load_bundle(mode)
    base = {
        "provenance": mode,
        "harvest_date": harvest.isoformat(),
        "price": None,
        "lower": None,
        "upper": None,
        "history": [],
        "volatility": None,
        "model": None,
        "warning": None,
        "price_scope": f"{market}, {district}",
        "estimate_type": None,
        "reference_market": False,
    }
    planning_date = min(as_of, date.today())
    if mode == "synthetic":
        planning_date = min(planning_date, date(2026, 12, 1))
    cutoff = month_index(planning_date) - 1
    target = month_index(harvest)

    def unavailable(message):
        result = {**base, "warning": message}
        if mode == "observed":
            reference = district_model_reference(
                result, bundle, series, crop, district, market, cutoff, target
            )
            if reference:
                return reference
            return observed_reference(result, series, crop, district, market, cutoff, target)
        return result

    key = (district, market, crop, mode)
    if key not in series:
        return unavailable(
            "No trained model for this data mode."
            if not bundle
            else "No matching market and crop history."
        )
    values = series[key]
    past = {m: p for m, p in values.items() if m <= cutoff}
    if not past:
        return unavailable("No historical observations available before planning date.")
    base.update(history_fields(past))
    if not bundle:
        return unavailable("No trained model for this data mode.")
    inputs = model_input(values, cutoff, target, bundle)
    if not inputs:
        return unavailable(
            "Forecast unavailable: history is incomplete, stale, beyond twelve months, or failed evaluation."
        )
    return model_result(
        base,
        bundle,
        inputs,
        target,
        "Synthetic market forecast for demonstration only."
        if mode == "synthetic"
        else "Empirical interval; future price is uncertain.",
    )
