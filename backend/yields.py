"""Observed district yield adjustment from the trained APY model (see ml/yield_model.py)."""

import hashlib
import math
import pickle
from functools import lru_cache

import numpy as np
import pandas as pd

from ml.data import ROOT
from ml.yield_model import APY, SEASON_PREFIX, WEATHER, app_district

METHOD = "Observed district model: Telangana state average × district-season factor (DES APY 1997–2019) × weather adjustment"


@lru_cache(maxsize=1)
def bundle():
    path = ROOT / "models/yield_observed.pkl"
    if not (path.exists() and APY.exists() and WEATHER.exists()):
        return None
    with path.open("rb") as f:
        data = pickle.load(f)
    sources = data["metadata"]["sources"]
    if (
        sources["apy_sha256"] != hashlib.sha256(APY.read_bytes()).hexdigest()
        or sources["weather_sha256"] != hashlib.sha256(WEATHER.read_bytes()).hexdigest()
        or not data["metadata"].get("usable")
    ):
        return None
    return data


def weather_multiplier(data, crop, season, district, temperature=None, rainfall=None):
    """Ratio of the model prediction with farmer-entered season weather to climatology."""
    model, meta = data["model"], data["metadata"]
    cols = meta.get("features") or []
    clim = meta.get("climatology", {}).get(f"{district}|{season}")
    if model is None or clim is None or (temperature is None and rainfall is None):
        return 1.0, False
    base = {c: 0.0 for c in cols}
    if f"crop_{crop}" in base:
        base[f"crop_{crop}"] = 1.0
    if "season_rabi" in base:
        base["season_rabi"] = float(season == "Rabi")
    scenario = dict(base)
    prefix = SEASON_PREFIX[season]
    used = False
    # Farmer-entered season totals become standardized anomalies; other weather stays climatological.
    for name, value in (("rain_total", rainfall), ("tmean", temperature)):
        if value is not None and prefix + name in scenario:
            scenario[prefix + name] = (float(value) - clim[f"{name}_mean"]) / clim[f"{name}_std"]
            used = True
    if not used:
        return 1.0, False
    frame = pd.DataFrame([base, scenario])[cols]
    neutral, adjusted = model.predict(frame)
    return float(np.clip(math.exp(adjusted - neutral), 0.5, 1.5)), True


def district_yield(crop, p, state_average):
    data = bundle()
    if data is None:
        return None
    meta = data["metadata"]
    district = app_district(p["district"])
    factor = meta["district_factors"].get(f"{district}|{crop['id']}|{p['season']}")
    if factor is None:
        return None
    multiplier, weather_used = weather_multiplier(
        data,
        crop["id"],
        p["season"],
        district,
        p.get("seasonal_temperature"),
        p.get("seasonal_rainfall"),
    )
    expected = state_average * factor["factor"] * multiplier
    lo, hi = meta["interval_log"]
    return {
        "expected": expected,
        "lower": expected * math.exp(lo),
        "upper": expected * math.exp(hi),
        "district_factor": factor["factor"],
        "factor_years": factor["years"],
        "weather_multiplier": round(multiplier, 3),
        "weather_used": weather_used,
        # Observed year-to-year spread for this district, crop and season (log ratio SD).
        "variability": factor["anomaly_sd"]
        if math.isfinite(factor.get("anomaly_sd", float("nan")))
        else (math.exp(hi) - math.exp(lo)) / 4,
        "factor_clipped": factor.get("clipped", False),
        "model": meta["selected"],
        "test_mape": meta.get("refit_test", {}).get("mape"),
        "interval_coverage": meta.get("test_interval_coverage"),
    }
