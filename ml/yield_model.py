"""Observed district yield model for Telangana (DES APY 1997-2019 + Open-Meteo reanalysis).

Target: log(yield_t / trailing mean of the previous five reported years) for one district, crop and
season. The ratio is unit-free, so rice (milled), cotton (lint bales) and other crops can be pooled
and later rescaled to the planner's quintal/acre product basis. Features use only weather of the
growing season and history known before the season; selection uses the validation years only.
"""

import argparse
import hashlib
import json
import math
import pickle

import numpy as np
import pandas as pd

from ml.data import ROOT

APY = ROOT / "data/raw/apy_telangana.csv"
WEATHER = ROOT / "data/raw/weather_daily_history.csv"
CLIM_END = 2008  # weather climatology uses only years before the first CV fold
CV_YEARS = range(2009, 2016)  # rolling-origin validation years (>=9 training years each); 2016+ is the held-out test
DEV_END = 2015
HISTORY = 5
OUTLIER_RATIO = 2.5
APP_DISTRICT = {"Mahabubnagar": "MAHBUBNAGAR"}

WEATHER_FEATURES = {
    "rain": ["rain_total", "rain_early", "rain_late", "rainy_days", "heavy_days"],
    "dryness": ["max_dry_spell", "water_balance"],
    "heat": ["tmean", "tmax", "hot_days"],
}
RAW_WEATHER = [c for group in WEATHER_FEATURES.values() for c in group]
SEASON_PREFIX = {"Kharif": "k_", "Rabi": "r_"}
# Weather effects differ by season (monsoon moisture vs. winter heat), so each season gets its
# own standardized columns; the other season's columns are zero.
GROUPS = {
    "history": ["lag1_ratio", "trend_slope", "history_cv"],
    "area": ["area_ratio"],
    **{
        f"{season.lower()}_{name}": [prefix + c for c in cols]
        for season, prefix in SEASON_PREFIX.items()
        for name, cols in WEATHER_FEATURES.items()
    },
    "calendar": ["year_index", "post_2016_boundaries"],
}
CATEGORICAL = ["crop_maize", "crop_cotton", "crop_chilli", "crop_groundnut", "season_rabi"]


def season_window(season, year):
    if season == "Kharif":
        return pd.Timestamp(year, 6, 1), pd.Timestamp(year, 10, 31)
    return pd.Timestamp(year, 11, 1), pd.Timestamp(year + 1, 3, 31)


def longest_dry_spell(rain):
    best = run = 0
    for value in rain:
        run = run + 1 if value < 1 else 0
        best = max(best, run)
    return best


def weather_table(path=WEATHER):
    daily = pd.read_csv(path, parse_dates=["date"]).sort_values(["district", "date"])
    rows = []
    for district, frame in daily.groupby("district"):
        frame = frame.set_index("date")
        for year in range(frame.index.year.min(), frame.index.year.max() + 1):
            for season in ("Kharif", "Rabi"):
                start, end = season_window(season, year)
                part = frame.loc[start:end]
                if len(part) < (end - start).days * 0.95:
                    continue
                middle = start + (end - start) / 2
                hot = 38 if season == "Kharif" else 35
                rows.append(
                    {
                        "district": district,
                        "crop_year": year,
                        "season": season,
                        "rain_total": part.rain_mm.sum(),
                        "rain_early": part.loc[:middle].rain_mm.sum(),
                        "rain_late": part.loc[middle:].rain_mm.sum(),
                        "rainy_days": int((part.rain_mm >= 2.5).sum()),
                        "heavy_days": int((part.rain_mm >= 50).sum()),
                        "max_dry_spell": longest_dry_spell(part.rain_mm.to_numpy()),
                        "water_balance": part.rain_mm.sum() - part.et0_mm.sum(),
                        "tmean": part.tmean.mean(),
                        "tmax": part.tmax.mean(),
                        "hot_days": int((part.tmax >= hot).sum()),
                    }
                )
    return pd.DataFrame(rows)


def climatology(weather, last_year):
    """Per district-season mean and standard deviation from years up to last_year only."""
    base = weather[weather.crop_year <= last_year].groupby(["district", "season"])[RAW_WEATHER]
    mean, std = base.mean(), base.std().replace(0, 1)
    return mean.join(std, lsuffix="_mean", rsuffix="_std")


def weather_anomalies(weather, clim):
    joined = weather.join(clim, on=["district", "season"])
    out = joined[["district", "crop_year", "season"]].copy()
    for col in RAW_WEATHER:
        z = (joined[col] - joined[f"{col}_mean"]) / joined[f"{col}_std"]
        for season, prefix in SEASON_PREFIX.items():
            out[prefix + col] = z.where(joined.season == season, 0.0)
    return out


def history_frame(path=APY):
    apy = pd.read_csv(path)
    apy = apy.sort_values(["district", "crop", "season", "crop_year"])
    key = ["district", "crop", "season"]
    median = apy.groupby(key)["yield"].transform("median")
    apy["quality_outlier"] = (apy["yield"] / median).apply(
        lambda r: r > OUTLIER_RATIO or r < 1 / OUTLIER_RATIO
    )
    rows = []
    for (district, crop, season), frame in apy[~apy.quality_outlier].groupby(key):
        values = frame.set_index("crop_year")
        years = list(values.index)
        for i, year in enumerate(years):
            prior = values.loc[years[max(0, i - HISTORY) : i]]
            if len(prior) < 3:
                continue
            baseline = prior["yield"].mean()
            slope = np.polyfit(prior.index - year, np.log(prior["yield"]), 1)[0]
            rows.append(
                {
                    "district": district,
                    "crop": crop,
                    "season": season,
                    "crop_year": year,
                    "yield": values.loc[year, "yield"],
                    "baseline": baseline,
                    "target": math.log(values.loc[year, "yield"] / baseline),
                    "lag1_ratio": math.log(prior["yield"].iloc[-1] / baseline),
                    "trend_slope": slope,
                    "history_cv": prior["yield"].std() / baseline,
                    "area_ratio": math.log(values.loc[year, "area_ha"] / prior["area_ha"].mean()),
                    "year_index": year - 1997,
                    "post_2016_boundaries": int(year >= 2016),
                    **{f"crop_{c}": int(crop == c) for c in ("maize", "cotton", "chilli", "groundnut")},
                    "season_rabi": int(season == "Rabi"),
                }
            )
    return pd.DataFrame(rows), apy


def build_dataset():
    frame, apy = history_frame()
    weather = weather_table()
    clim = climatology(weather, CLIM_END)
    data = frame.merge(
        weather_anomalies(weather, clim), on=["district", "crop_year", "season"], how="inner"
    )
    return data.dropna().reset_index(drop=True), apy, weather


class Demeaned:
    """Learn deviations from each crop-season's training-mean anomaly.

    Without this, models absorb the 1997-2008 average yield growth as an intercept and carry it
    into later years, where growth stalled. Predictions at climatological weather and neutral
    history are therefore close to the trailing five-year mean, as in the baseline.
    """

    def __init__(self, estimator):
        self.estimator = estimator

    @staticmethod
    def _keys(x):
        return x[CATEGORICAL].astype(int).astype(str).agg("".join, axis=1)

    def fit(self, x, y):
        y = pd.Series(np.asarray(y), index=x.index)
        self.means_ = y.groupby(self._keys(x)).mean().to_dict()
        self.estimator.fit(x, y - self._keys(x).map(self.means_).fillna(0))
        return self

    def predict(self, x):
        return self.estimator.predict(x)


def make_model(kind):
    return Demeaned(_estimator(kind))


def _estimator(kind):
    if kind == "Ridge":
        from sklearn.linear_model import Ridge
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        return make_pipeline(StandardScaler(), Ridge(alpha=10.0))
    if kind == "Random Forest":
        from sklearn.ensemble import RandomForestRegressor

        return RandomForestRegressor(
            n_estimators=200, min_samples_leaf=8, max_features=0.5, n_jobs=-1, random_state=42
        )
    from xgboost import XGBRegressor

    return XGBRegressor(
        n_estimators=250,
        max_depth=3,
        learning_rate=0.04,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=5,
        reg_lambda=2.0,
        n_jobs=2,
        random_state=42,
    )


def scores(frame, log_pred):
    predicted = frame["baseline"].to_numpy() * np.exp(log_pred)
    actual = frame["yield"].to_numpy()
    ape = np.abs(actual - predicted) / actual
    per_crop = {
        crop: round(float(100 * np.mean(ape[(frame.crop == crop).to_numpy()])), 2)
        for crop in sorted(frame.crop.unique())
    }
    return {
        "mape": round(float(100 * ape.mean()), 2),
        "median_ape": round(float(100 * np.median(ape)), 2),
        "log_rmse": round(float(np.sqrt(np.mean((np.log(actual) - np.log(predicted)) ** 2))), 4),
        "per_crop_mape": per_crop,
        "rows": int(len(frame)),
    }


def fit_predict(kind, cols, train, other):
    model = make_model(kind).fit(train[cols], train["target"])
    return model, model.predict(other[cols])


def rolling_predict(kind, cols, dev):
    """Expanding-window, one-year-ahead predictions for every CV year (no future rows used)."""
    pred = np.full(len(dev), np.nan)
    for year in CV_YEARS:
        rows = (dev.crop_year == year).to_numpy()
        past = dev[dev.crop_year < year]
        if rows.any():
            pred[rows] = make_model(kind).fit(past[cols], past["target"]).predict(dev.loc[rows, cols])
    return pred


def select_features(dev, kind):
    """Greedy forward selection over feature groups, scored by rolling-origin CV MAPE only."""
    folds = dev[dev.crop_year.isin(CV_YEARS)]
    mask = dev.crop_year.isin(CV_YEARS).to_numpy()
    chosen, trace = [], []
    best = scores(folds, np.zeros(len(folds)))["mape"]
    trace.append({"groups": ["baseline only"], "cv_mape": best})
    remaining = list(GROUPS)
    while remaining:
        trial = []
        for group in remaining:
            cols = CATEGORICAL + [c for g in chosen + [group] for c in GROUPS[g]]
            pred = rolling_predict(kind, cols, dev)[mask]
            trial.append((scores(folds, pred)["mape"], group))
        mape, group = min(trial)
        if mape >= best - 0.1:  # require a real CV gain
            break
        best = mape
        chosen.append(group)
        remaining.remove(group)
        trace.append({"groups": list(chosen), "cv_mape": mape})
    return chosen, best, trace


def permutation_importance(model, frame, cols, seed=42):
    rng = np.random.default_rng(seed)
    base = scores(frame, model.predict(frame[cols]))["mape"]
    result = {}
    for col in cols:
        shuffled = frame.copy()
        shuffled[col] = rng.permutation(shuffled[col].to_numpy())
        result[col] = round(scores(frame, model.predict(shuffled[cols]))["mape"] - base, 3)
    return dict(sorted(result.items(), key=lambda kv: -kv[1]))


FACTOR_YEARS, FACTOR_PRIOR, FACTOR_LIMITS = 10, 3, (0.5, 1.5)


def district_factors(apy, data):
    """District-season yield relative to the Telangana all-season yield (unit-free).

    Ratios from the last ten reported years are shrunk toward 1 (a prior worth three years) and
    clipped, because post-2016 district records are smaller and noisier. anomaly_sd is the observed
    year-to-year standard deviation of log(yield / trailing mean) for that district-crop-season.
    """
    clean = apy[~apy.quality_outlier]
    state = clean.groupby(["crop", "crop_year"])[["production", "area_ha"]].sum()
    state_yield = state.production / state.area_ha
    spread = data.groupby(["district", "crop", "season"])["target"].std()
    factors = {}
    for (district, crop, season), frame in clean.groupby(["district", "crop", "season"]):
        recent = frame.sort_values("crop_year").tail(FACTOR_YEARS)
        ratios = recent["yield"].to_numpy() / state_yield.loc[
            [(crop, y) for y in recent.crop_year]
        ].to_numpy()
        n = len(ratios)
        raw = float(np.mean(ratios))
        shrunk = 1 + (raw - 1) * n / (n + FACTOR_PRIOR)
        factors[f"{district}|{crop}|{season}"] = {
            "factor": round(float(np.clip(shrunk, *FACTOR_LIMITS)), 4),
            "raw_factor": round(raw, 4),
            "clipped": not FACTOR_LIMITS[0] <= shrunk <= FACTOR_LIMITS[1],
            "anomaly_sd": round(float(spread.get((district, crop, season), np.nan)), 4),
            "years": [int(recent.crop_year.min()), int(recent.crop_year.max())],
        }
    return factors


def train(model_dir=ROOT / "models"):
    data, apy, weather = build_dataset()
    dev = data[data.crop_year <= DEV_END].reset_index(drop=True)
    test = data[data.crop_year > DEV_END].reset_index(drop=True)
    cv_mask = dev.crop_year.isin(CV_YEARS).to_numpy()
    folds = dev[cv_mask]
    if min(len(folds), len(test)) < 50:
        raise ValueError("Insufficient observed yield rows for chronological evaluation")

    def evaluate(name, kind, groups):
        cols = CATEGORICAL + [c for g in groups for c in GROUPS[g]]
        cv_pred = rolling_predict(kind, cols, dev)[cv_mask]
        _, test_pred = fit_predict(kind, cols, dev, test)
        return {
            "model": name,
            "kind": kind,
            "groups": groups,
            "validation": scores(folds, cv_pred),
            "test": scores(test, test_pred),
        }

    candidates = [
        {
            "model": "Trailing 5-year mean",
            "groups": [],
            "validation": scores(folds, np.zeros(len(folds))),
            "test": scores(test, np.zeros(len(test))),
        },
        {
            "model": "Previous year",
            "groups": [],
            "validation": scores(folds, folds["lag1_ratio"].to_numpy()),
            "test": scores(test, test["lag1_ratio"].to_numpy()),
        },
    ]
    traces = {}
    for kind in ("Ridge", "Random Forest", "XGBoost"):
        candidates.append(evaluate(f"{kind} (all features)", kind, list(GROUPS)))
        groups, _, traces[kind] = select_features(dev, kind)
        candidates.append(evaluate(f"{kind} (selected features)", kind, groups))
    # Selection uses rolling-origin CV only; the 2016+ test years are never used to choose.
    best = min(candidates, key=lambda c: c["validation"]["mape"])
    kind = best.get("kind")
    baseline = candidates[0]
    meta = {
        "provenance": "observed",
        "task": "District-season yield relative to trailing five-year mean",
        "selected": best["model"],
        "selected_groups": best["groups"],
        "models": candidates,
        "feature_selection_trace": traces,
        "split": {
            "train_years": [int(dev.crop_year.min()), CV_YEARS[0] - 1],
            "validation_years": [CV_YEARS[0], CV_YEARS[-1]],
            "test_years": [DEV_END + 1, int(test.crop_year.max())],
        },
        "validation_method": "Expanding-window one-year-ahead rolling-origin CV; each year predicted from earlier years only",
        "rows": [int((dev.crop_year < CV_YEARS[0]).sum()), len(folds), len(test)],
        "quality_outliers_removed": int(apy.quality_outlier.sum()),
        "sources": {
            "apy_sha256": hashlib.sha256(APY.read_bytes()).hexdigest(),
            "weather_sha256": hashlib.sha256(WEATHER.read_bytes()).hexdigest(),
        },
        "district_factors": district_factors(apy, data),
        "climatology": {
            f"{d}|{s}": {k: round(float(v), 3) for k, v in row.items()}
            for (d, s), row in climatology(weather, CLIM_END).iterrows()
        },
        "weather_note": f"Weather features are season anomalies versus 1997-{CLIM_END} district climatology. "
        "Planning uses climatology (zero anomaly) unless a farmer enters seasonal rainfall/temperature.",
    }
    model, cols = None, []
    if kind:
        cols = CATEGORICAL + [c for g in best["groups"] for c in GROUPS[g]]
        residual = folds["target"].to_numpy() - rolling_predict(kind, cols, dev)[cv_mask]
        model = make_model(kind).fit(dev[cols], dev["target"])
        test_pred = model.predict(test[cols])
        meta["permutation_importance_test"] = permutation_importance(model, test, cols)
    else:
        residual = folds["target"].to_numpy() - (
            folds["lag1_ratio"].to_numpy() if best["model"] == "Previous year" else 0
        )
        test_pred = test["lag1_ratio"].to_numpy() if best["model"] == "Previous year" else np.zeros(len(test))
    lo, hi = np.quantile(residual, [0.05, 0.95])
    test_res = test["target"].to_numpy() - test_pred
    meta.update(
        features=cols,
        interval_log=[round(float(lo), 4), round(float(hi), 4)],
        interval="5th-95th percentile of rolling-CV log residuals; held-out coverage reported, not guaranteed",
        test_interval_coverage=round(float(np.mean((test_res >= lo) & (test_res <= hi))), 4),
        refit_test=scores(test, test_pred),
    )
    # Engineering gate: the held-out test must not be worse than the naive baseline.
    meta["usable"] = bool(
        meta["refit_test"]["mape"] <= min(35, baseline["test"]["mape"])
    )
    model_dir.mkdir(exist_ok=True, parents=True)
    with (model_dir / "yield_observed.pkl").open("wb") as f:
        pickle.dump({"model": model, "metadata": meta}, f)
    (model_dir / "yield_observed.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def app_district(name):
    return APP_DISTRICT.get(name, name.upper())


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    from ml.yield_model import train as module_train  # pickle classes under ml.yield_model

    result = module_train()
    summary = {k: result[k] for k in ("selected", "selected_groups", "rows", "split")}
    summary["models"] = [
        (m["model"], m["validation"]["mape"], m["test"]["mape"]) for m in result["models"]
    ]
    summary["refit_test"] = result.get("refit_test")
    summary["coverage"] = result.get("test_interval_coverage")
    summary["importance"] = result.get("permutation_importance_test")
    print(json.dumps(summary, indent=2))
