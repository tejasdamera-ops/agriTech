"""Direct multi-horizon forecasting using only information at the forecast origin."""

import argparse
import hashlib
import json
import math
import pickle
from pathlib import Path

import numpy as np

from ml.data import ROOT, generate_demo, load_monthly, month_date

MAX_HORIZON = 12


def features(series, origin, target):
    if (
        not all(origin - i in series for i in range(6))
        or target - 12 > origin
        or target - 12 not in series
    ):
        return None
    recent = np.array([series[origin - i] for i in range(6)])
    scale = float(recent[0])
    # Normalized prices allow one pooled model across crops and markets.
    return [
        *(recent[1:] / scale),
        float(recent[:3].mean() / scale),
        float(recent.mean() / scale),
        float(recent.std() / scale),
        series[target - 12] / scale,
        (target - origin) / 12,
        math.sin(target * math.tau / 12),
        math.cos(target * math.tau / 12),
    ]


def observations(series, first_origin, last_origin, last_target):
    rows = []
    for key, values in series.items():
        for origin in range(first_origin, last_origin + 1):
            for h in range(1, MAX_HORIZON + 1):
                target = origin + h
                if target > last_target or target not in values:
                    continue
                x = features(values, origin, target)
                if x is not None:
                    rows.append((x, values[target], values[origin], values[target - 12], key))
    return rows


def metrics(actual, predicted):
    err = np.asarray(actual) - np.asarray(predicted)
    return {
        "mae": round(float(np.mean(abs(err))), 2),
        "rmse": round(float(np.sqrt(np.mean(err**2))), 2),
        "wape": round(float(100 * np.sum(abs(err)) / np.sum(abs(actual))), 2),
    }


def predict(model, xs, naive, scales):
    if model["kind"] == "Seasonal naive":
        return np.asarray(naive)
    if model["kind"] == "Ridge (NumPy)":
        ratio = np.column_stack([np.ones(len(xs)), xs]) @ model["weights"]
    else:
        ratio = model["estimator"].predict(xs)
    return np.maximum(1, ratio * np.asarray(scales))


def train(path: Path, model_dir: Path):
    series = load_monthly(path)
    all_months = sorted({i for s in series.values() for i in s})
    if len(all_months) < 60:
        raise ValueError(
            "Need at least 60 distinct monthly observations before attempting chronological evaluation"
        )
    first, last = all_months[0], all_months[-1]
    train_end = first + int((last - first) * 0.60)
    val_end = first + int((last - first) * 0.80)
    partitions = [
        observations(series, first, train_end - 1, train_end),
        observations(series, train_end, val_end - 1, val_end),
        observations(series, val_end, last - 1, last),
    ]
    if any(len(p) < 30 for p in partitions):
        raise ValueError("Insufficient consecutive history for all three chronological partitions")

    def arrays(rows):
        return tuple(np.array([r[i] for r in rows], dtype=float) for i in range(4))

    tx, ty, ts, tn = arrays(partitions[0])
    vx, vy, vs, vn = arrays(partitions[1])
    ex, ey, es, en = arrays(partitions[2])
    design = np.column_stack([np.ones(len(tx)), tx])
    reg = np.eye(design.shape[1]) * 0.5
    reg[0, 0] = 0
    candidates = [
        {"kind": "Seasonal naive"},
        {
            "kind": "Ridge (NumPy)",
            "weights": np.linalg.solve(design.T @ design + reg, design.T @ (ty / ts)),
        },
    ]
    try:
        from sklearn.ensemble import RandomForestRegressor

        estimator = RandomForestRegressor(
            n_estimators=65, max_depth=10, min_samples_leaf=12, n_jobs=2, random_state=42
        ).fit(tx, ty / ts)
        candidates.append({"kind": "Random Forest", "estimator": estimator})
    except ImportError:
        pass
    try:
        from xgboost import XGBRegressor

        estimator = XGBRegressor(
            n_estimators=100, max_depth=4, learning_rate=0.07, n_jobs=2, random_state=42
        ).fit(tx, ty / ts)
        candidates.append({"kind": "XGBoost", "estimator": estimator})
    except ImportError:
        pass
    results = []
    for model in candidates:
        results.append(
            {
                "model": model["kind"],
                "validation": metrics(vy, predict(model, vx, vn, vs)),
                "test": metrics(ey, predict(model, ex, en, es)),
            }
        )
    best = min(range(len(candidates)), key=lambda i: results[i]["validation"]["wape"])
    selected = candidates[best]
    val_pred = predict(selected, vx, vn, vs)
    residuals = abs(vy - val_pred) / val_pred
    band = float(np.quantile(residuals, 0.9))
    test_pred = predict(selected, ex, en, es)
    coverage = float(np.mean(abs(ey - test_pred) <= test_pred * band))
    provenance = next(iter(series))[3]
    if any(key[3] != provenance for key in series):
        raise ValueError("Mixed provenance training prohibited")
    meta = {
        "provenance": provenance,
        "selected": selected["kind"],
        "models": results,
        "rows": list(map(len, partitions)),
        "split": {
            "train_targets_through": str(month_date(train_end)),
            "validation_targets_through": str(month_date(val_end)),
            "test_targets_through": str(month_date(last)),
        },
        "relative_band": band,
        "test_interval_coverage": coverage,
        "interval": "Empirical 90th percentile of absolute relative validation residuals; test coverage reported; not guaranteed",
        "max_horizon_months": 12,
        "usable": results[best]["test"]["wape"] <= 35,
        "source_file": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    model_dir.mkdir(exist_ok=True, parents=True)
    with (model_dir / f"{provenance}.pkl").open("wb") as file:
        pickle.dump({"model": selected, "metadata": meta}, file)
    (model_dir / f"{provenance}.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--observed", action="store_true")
    args = parser.parse_args()
    path = (
        ROOT / "data/processed/observed.csv"
        if args.observed
        else ROOT / "data/demo/market_prices.csv"
    )
    if not args.observed and not path.exists():
        generate_demo(path)
    print(json.dumps(train(path, ROOT / "models"), indent=2))
