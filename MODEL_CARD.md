# Model card — harvest-period price forecasting

## Intended scope

Forecast a wholesale market modal price in INR/quintal 1–12 months ahead for five crops in supported Telangana markets. The active artifact is the observed Random Forest model documented in the December 19 update below. The earlier synthetic benchmark is retained separately solely for reproducibility and does not measure market performance.

## Training procedure

The data generator uses seeded random market-specific noise, drift and seasonality (5 markets × 5 crops × 203 months). Monthly grouping takes medians. A direct forecast uses the most recent price as scale, five lag ratios, three- and six-month means, recent standard deviation, previous-year target-month price, target month sine/cosine and forecast horizon. The previous-year value must be available at the forecast origin. Pooling normalized features across series improves sample count, while crop and market histories remain distinct. Market arrival and weather features are omitted because no reliable aligned observations were acquired.

Training targets end February 2020, validation targets end June 2023, test targets end November 2026. Validation origins follow the training target cutoff and test origins follow the validation cutoff. Features never use prices later than the origin. Validation WAPE selects the model. Validation relative residuals set a symmetric empirical interval; the held-out test checks coverage. Saved model and metadata are `models/synthetic.pkl` and `models/synthetic.json`. The SHA-256 digest binds an artifact to the exact training CSV. The demonstration information date is frozen in December 2026 so the sample June 2027 plan remains reproducible.

## Actual executed results (synthetic only)

| Model | Validation WAPE | Test MAE (INR/q) | Test RMSE (INR/q) | Test WAPE |
|---|---:|---:|---:|---:|
| Seasonal naive | 7.27% | 488.31 | 726.87 | 7.43% |
| NumPy ridge | 6.21% | 411.04 | 607.69 | 6.26% |
| Random Forest | 6.22% | 406.82 | 601.37 | 6.19% |
| XGBoost | 6.15% | 404.50 | 598.89 | 6.16% |

Train 32,625, validation 10,350, test 10,650 direct forecasting samples. XGBoost selected via validation WAPE. Test WAPE improves by 1.27 percentage points over the seasonal baseline on **synthetic generated prices**. Relative interval radius is 12.846% of estimate. Held-out empirical coverage is 90.385%. This interval is approximate because the same validation partition selects model and estimates the error band. Test rows overlap in origin/target and coverage is not a guarantee. No actual future prices are guaranteed.

## Guardrails and limitations

- Missing market/crop history, stale history, forecast horizon longer than 12 months, older-than-calibration origins, incomplete lags or test WAPE above 35% return unavailable. The threshold is an engineering minimum, not proof of market relevance.
- Market shocks, demand changes, weather, grade and arrivals may affect real prices. Establish separate backtests for verified market/commodity series and calibration by horizon, then monitor drift. Observed test metrics will replace these synthetic-only results in observed mode.
- Pickle artifacts are generated locally and loaded only from the project's model directory. Do not use untrusted pickle files. Recreate with `python -m ml.train` after dependency changes.

# Model card — observed district yield model

**Scope.** Relative district-season yield for paddy, maize, cotton, dry chilli and groundnut in Telangana. Trained on **observed** DES APY district statistics (1997–2019) and Open-Meteo reanalysis. No synthetic data is used. Code: `ml/yield_model.py`; artifacts: `models/yield_observed.pkl` and `.json`. Retrain: `python -m scripts.download_apy`, `python -m scripts.download_weather_history`, `python -m ml.yield_model`.

**Method.** The target is log(yield ÷ trailing five-year mean). Candidate feature groups are history, area, calendar, and season-specific standardized weather anomalies (rain, dryness, heat). Groups are chosen by greedy forward selection using expanding-window CV (2009–2015). Ridge, Random Forest and XGBoost are compared with trailing-mean and previous-year baselines. Models learn deviations from crop-season training means.

| Model | Rolling-CV MAPE 2009–15 | Test MAPE 2016–19 | Test median APE |
|---|---:|---:|---:|
| Trailing 5-year mean | 19.33% | 21.13% | 18.37% |
| Previous year | 21.85% | 21.29% | 15.62% |
| Ridge (all) | 22.06% | 20.17% | 17.18% |
| Ridge (Kharif heat) | 18.77% | 21.21% | 18.47% |
| Random Forest (all) | 18.98% | 19.68% | 17.26% |
| **Random Forest (Kharif heat + history), selected** | **18.42%** | **20.97%** | 18.59% |
| XGBoost (all) | 19.74% | 20.62% | 18.65% |
| XGBoost (selected = categorical only) | 19.34% | 21.16% | 18.35% |

The test held out 283 rows. Interval: 5th–95th percentile of CV log residuals [−0.378, +0.387]. Empirical test coverage was 79.2%, below the nominal 90%. Test permutation importance was highest for history trend and hot days. Mean and maximum Kharif temperature had negative test importance, a sign of unstable weather effects.

**Limitations.** The gain over the baseline is small, and district yields are noisy. The data comes from an unofficial mirror not yet checked against DES. It contains no years after 2019. Districts were reorganised in 2016, so later rows under old names cover smaller areas. Each district uses one grid point of weather. Season windows are assumed (Kharif Jun–Oct, Rabi Nov–Mar). The farmer's seasonal temperature is applied as a Jun–Oct anomaly. Chilli product basis is still unverified.


## Active observed price model (19 December 2026)

This supersedes the synthetic demo benchmark for the normal planner. Official data.gov.in historical archive, 422,733 valid price observations, five districts, 102 normalized market names, December 2001–December 2026. Model evaluated on contiguous available monthly market-crop observations, chronological target splits through December 2016 (train), December 2021 (validation), December 2026 (test). Sample counts 89,779 / 23,713 / 26,876.

| Model | Validation WAPE | Test WAPE | Test MAE (₹/q) |
|---|---:|---:|---:|
| Seasonal naive | 11.89% | 15.07% | 552.94 |
| Ridge | 10.38% | 12.80% | 469.74 |
| Random Forest | 10.17% | 12.45% | 457.07 |
| XGBoost | 10.20% | 12.76% | 468.26 |

Selected Random Forest by validation WAPE, independent test RMSE ₹1,307.90/q; empirical interval coverage 90.12%. The observed metrics apply to eligible exact-market origins only. For sparse series, use a transparent historical seasonal reference rather than a model prediction. The reference range is historical variation, with no calibrated probability coverage. Reporting freshness and price geography are shown to the farmer.

When the selected market lacks eligible model inputs, the planner first tries another observed market in the same district for the same crop. Market selection uses origin recency and available history. The output names the reference market, and its interval describes uncertainty for that market. Differences between the reference and selected market have not been calibrated. If no same-district market meets the model requirements, the planner uses the existing labelled historical seasonal estimate when available.
