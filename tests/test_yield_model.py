import json

import numpy as np
import pandas as pd
import pytest

from backend.planning import CROP_MAP, yield_estimate
from backend.yields import bundle
from ml.data import ROOT
from ml.yield_model import history_frame, longest_dry_spell, scores, season_window

META = ROOT / "models/yield_observed.json"
PROFILE = dict(district="Warangal", season="Kharif", sowing_date="2027-06-10")


def test_season_windows_and_dry_spell():
    assert season_window("Kharif", 2010) == (pd.Timestamp(2010, 6, 1), pd.Timestamp(2010, 10, 31))
    assert season_window("Rabi", 2010) == (pd.Timestamp(2010, 11, 1), pd.Timestamp(2011, 3, 31))
    assert longest_dry_spell([0, 0, 5, 0, 0, 0, 2]) == 3


def test_history_features_use_only_prior_years():
    frame, apy = history_frame()
    assert set(apy["crop"]) == {"paddy", "maize", "cotton", "chilli", "groundnut"}
    row = frame[(frame.district == "WARANGAL") & (frame.crop == "maize") & (frame.season == "Kharif")].iloc[0]
    clean = apy[~apy.quality_outlier]
    prior = clean[
        (clean.district == "WARANGAL")
        & (clean.crop == "maize")
        & (clean.season == "Kharif")
        & (clean.crop_year < row.crop_year)
    ].tail(5)
    assert row.baseline == pytest.approx(prior["yield"].mean())
    assert row.target == pytest.approx(np.log(row["yield"] / row.baseline))


def test_scores_are_unit_free():
    frame = pd.DataFrame({"baseline": [10.0, 2.0], "yield": [11.0, 2.2], "crop": ["paddy", "cotton"]})
    result = scores(frame, np.zeros(2))
    assert result["mape"] == pytest.approx(100 / 11, abs=0.01)


@pytest.mark.skipif(not META.exists(), reason="Yield model not trained")
def test_model_metadata_is_observed_and_chronological():
    meta = json.loads(META.read_text(encoding="utf-8"))
    assert meta["provenance"] == "observed"
    split = meta["split"]
    assert split["train_years"][1] < split["validation_years"][0] <= split["validation_years"][1] < split["test_years"][0]
    baseline = next(m for m in meta["models"] if m["model"] == "Trailing 5-year mean")
    assert meta["selected"] in {m["model"] for m in meta["models"]}
    assert baseline["test"]["rows"] == meta["rows"][2]


@pytest.mark.skipif(bundle() is None, reason="Yield model not trained or data changed")
def test_planner_uses_district_model_and_overrides_win():
    crop = CROP_MAP["maize"]
    result = yield_estimate(crop, dict(PROFILE))
    assert result["method"].startswith("Observed district model")
    assert 0 < result["lower"] < result["expected"] < result["upper"]
    assert result["weather_multiplier"] == 1.0  # climatology unless the farmer enters weather
    dry = yield_estimate(crop, dict(PROFILE, seasonal_rainfall=150.0))
    assert 0.5 <= dry["weather_multiplier"] <= 1.5
    override = yield_estimate(crop, dict(PROFILE, yield_overrides={"maize": 20}))
    assert override["expected"] == 20 and override["method"] == "Farmer estimate"
