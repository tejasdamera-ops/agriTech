# AgriPlan AI — Project status

**Last updated:** 19 December 2026, Telangana/India. Repository started empty.

## Execution plan and completed phases

| Phase | Status | Result |
|---|---|---|
| 1. Environment, research, architecture | Complete | Windows PowerShell, Python 3.13.7, Node 22.19.0. Official government, university, FAO and Open-Meteo source registry; modular React/FastAPI/SQLite design. |
| 2. Data acquisition and database | Complete | 422,733 official AGMARKNET historical observations, 102 markets and five Telangana district areas, historical yield/weather data and live OGD access. |
| 3. Price model | Complete on observed data | Random Forest selected on chronological validation; observed held-out WAPE 12.45%. Historical seasonal references handle gaps. |
| 4. Decision engines | Complete | Explainable agronomic screening, regional yield and historical climate context, financial formulas, editable assumptions, risk weights, ranking, constrained allocation, custom validation. |
| 5. Backend API | Complete | FastAPI/Pydantic/SQLAlchemy, OpenAPI, weather, assistant fallback and optional Gemini chat, saved plans, health and transparency. |
| 6. Frontend | Complete | Eleven responsive views, English and Telugu navigation/forms/core labels and grounded assistant, loading/error/empty states, charts and sample profiles. |
| 7. Integration | Complete | Production frontend served by backend, Vite development proxy, live forecast and archive verified, bundled historical climate context, keyless offline assistant fallback. |
| 8. Validation | Complete | 9 Pytest tests, 2 frontend unit tests, 2 desktop/mobile Playwright tests passed; Ruff, ESLint, type check, compile and Vite build passed. Screenshots inspected and layout refined. |
| 10. Observed yield history and model | Complete | DES APY district statistics 1997–2019 (2,523 Telangana-region rows: paddy, maize, cotton, chilli, groundnut; Kharif/Rabi) and 76,968 Open-Meteo daily records (9 district centres, 1997–2020). Season-specific weather, history, area and calendar feature groups; rolling-origin CV feature selection; Random Forest district yield model wired into the planner. |
| 9. Documentation and deployment | Complete | README, diagrams, methodology, API reference, source registry, model card, pitch, demo script, judge Q&A, Windows start script, Linux/macOS instructions, Docker configuration. |

## Earlier development data and model evaluation (superseded by the 19 December upgrade below)

- Official AGMARKNET historical endpoint had DNS failures in the restricted environment and HTTP 403 on the authorized network retry. Proposed public research repository download returned 404. No genuine price dataset was retrieved. Observed-price import is supported with source URL, unit and licensing metadata and model training requires adequate consecutive history.
- Demo values are a deterministic synthetic generation (5 markets × 5 crops × 203 months). Synthetic default costs are labeled and editable. Real cultivation decisions require verified market data and cost assumptions.
- Telangana state yields come from Socio Economic Outlook 2026, 2023–24 and 2024–25. No district-level yield or cost regression was trained. Check chilli dry-product basis before real use.
- Actual Open-Meteo gridded archive collected 2021–2025 for Warangal, Karimnagar, Khammam, Nizamabad and Mahabubnagar. 1,826 records per district; 9,130 daily records total and 300 monthly summaries. Historical climate supports broad suitability screening, and live seven-day weather/previous-year archive were independently requested successfully.
- All training results are **synthetic price results only**. Validation WAPE: seasonal naive 7.27%, ridge 6.21%, Random Forest 6.22%, XGBoost 6.15%. Selected XGBoost held-out test WAPE 6.16%, MAE ₹404.50/q, RMSE ₹598.89/q. Seasonal naive test WAPE 7.43%. Empirical test interval coverage 90.385%. Train/validation/test direct forecast rows 32,625/10,350/10,650. Metadata is `models/synthetic.json`.


## Observed district yield model (19 December 2026)

- **Data.** `scripts/download_apy.py` downloads the DES Area-Production-Yield district export (via an unofficial GitHub mirror, because data.gov.in and DES endpoints timed out from this machine). It keeps 2,523 rows for the undivided Telangana districts (reported under Andhra Pradesh before 2014) and post-2014 Telangana, five crops, Kharif and Rabi, crop years 1997–2019. Source SHA-256 is in `data/raw/apy_telangana.json`. `scripts/download_weather_history.py` downloaded 76,968 Open-Meteo daily records (mean/max temperature, rain, FAO ET0) for 9 district centres, 1997–2020.
- **Target.** log(yield ÷ trailing five-year district-crop-season mean). It is unit-free, so rice (milled), cotton (lint bales) and the other crops can be pooled. 51 rows deviating more than 2.5× from their series median were removed as quality outliers.
- **Feature groups.** History (last-year ratio, five-year log trend, CV), sown-area change, calendar, and standardized weather anomalies (vs 1997–2008 district climatology) split by season: Kharif/Rabi rain, dryness (longest dry spell, rain − ET0) and heat (mean temperature, mean maximum, hot days). Models learn deviations from each crop-season training mean so 1997–2008 growth is not extrapolated.
- **Selection.** Greedy forward group selection scored by expanding-window one-year-ahead CV over 2009–2015 (539 rows; training starts with 688 rows). 2016–2019 (283 rows) is a held-out test that was never used for selection.
- **Actual results (observed data).** Rolling-CV MAPE: trailing mean 19.33%, Random Forest with **Kharif heat + history** 18.42% (selected), Ridge with Kharif heat 18.77%, XGBoost did not improve on the baseline. Held-out 2016–2019 test MAPE: selected 20.97% vs trailing mean 21.13% (median APE 18.59% vs 18.37%). Per-crop test MAPE: paddy 12.9%, maize 21.8%, cotton 24.0%, groundnut 24.2%, chilli 25.6%. The 5–95% interval covered 79.2% of test rows, below nominal 90%. **The improvement over a simple trailing mean is small. Rainfall groups were not selected.**
- **Planner use.** Expected yield = Telangana Socio Economic Outlook state average (quintals/acre) × district-season factor (2010–2019 district yield ÷ state yield, shrunk toward 1 and clipped to 0.5–1.5) × weather multiplier. The multiplier is 1 at climatology; it changes only when a farmer enters a Kharif seasonal temperature, the selected weather input. Risk uses the observed year-to-year SD for each district-crop-season. Farmer yield overrides still take precedence. The model only loads when data hashes match and the held-out test is not worse than the baseline.
- **Verification.** Pytest 14 passed (5 new yield tests), Ruff clean, ESLint, typecheck, two frontend unit tests and Vite build passed. Playwright desktop and mobile 2 passed against a fresh server on port 8010 with an isolated database. The Data & methods page shows the yield model table.

## Technical decisions

- Price model uses direct 1–12 month forecasting, normalized lag ratios, rolling means, price volatility and calendar features. Training CSV SHA-256 distinguishes dataset versions. Market arrivals and weather were excluded from price-model features because matching genuine market history was unavailable. Weather is used separately for historical suitability context.
- Risk and suitability are published, configurable heuristics. Budget, agronomy and available price data gate recommendations. Allocation uses a discrete 5% search (65% crop cap), budget and ordinal water units; permits fallow.
- Demo freezes December 2026 as its information date with June 2027 sample sowing dates. Farmer-entered dates remain editable; unavailable forecast horizons are guarded.
- SQLite is intended for a local no-registration demonstration. API integrations have timeouts and explicit unavailable results. Gemini provides optional qualitative contextual chat. Numerical explanations are generated from planner outputs.

## Final verified test results

- Repeated model training and metadata generated; database initialized with 5,075 synthetic price rows; four sample profiles produced recommendations and constrained allocations. Pytest **9 passed** in the final run. One library deprecation warning from Starlette TestClient/httpx was emitted.
- Ruff, `compileall`, ESLint, TypeScript typecheck, two frontend unit tests and production Vite build passed. Generated frontend JS is split into application and Recharts chunks.
- PowerShell startup script with `-SkipBuild` started Uvicorn and served the built application and API. Final production Playwright run **2 passed** (desktop Chrome and Pixel 7 mobile viewport) in 39.6 seconds, including farmer form, charts, comparisons, risk analysis, simulator, allocation constraints, Telugu switch, assistant fallback, transparency and saved-plan retrieval. Test plans were isolated from the main database.
- Live Open-Meteo current/7-day and historical archive returned HTTP 200; forced historical-service failure successfully returned the 12 bundled district-month records. API `/docs` returned 200. Browser screenshots inspected for desktop and mobile layout. Early sandbox localhost requests timed out; local-only elevated execution resolved the network restriction.
- Main application started at `http://127.0.0.1:8000` using the verified build and main database. Final HTTP smoke check returned 200, saved plan count was zero, and the grounded maize/chilli comparison returned the actual suitability, score, eligibility and risk values.

## Earlier limitations and next steps (updated by the latest section below)

1. Acquire verified, licensed AGMARKNET price and arrival observations with enough consistent history by market, commodity and grade; train observed mode and independently validate results. Real market forecasting accuracy remains unknown.
2. District yields now come from DES APY 1997–2019. Extend through 2024–25, verify the mirror against the official DES portal and map the 33 post-2016 districts. Add current cultivation expense observations, field water volume measurements, season-specific agronomic calibration and validation with extension workers. Historical climate gives context for suitability.
3. Technical source metadata and some advanced explanatory text remain English; core farmer workflow and assistant have Telugu support. Conduct field usability and accessibility evaluation with Telugu-speaking farmers.
4. Gemini live access is verified using the configured key, including English and Telugu questions. The fallback is verified. Docker configuration is supplied; Docker is unavailable locally, so a container build has not been executed.
5. For public deployment, add user isolation/authentication, production observability, rate limiting and privacy controls. Current project is a local hackathon demo.


## Gemini chat integration update

- The configured Gemini API key was verified with HTTP 200 without displaying or storing the key in project documentation.
- Chat now generates qualitative, farm-contextual responses in English and Telugu and appends deterministic planner calculations. Numeric model-generated responses are rejected; API failures fall back to verified templates. Synthetic provenance is preserved.
- Live English and Telugu assistant calls returned `Gemini + verified planner calculations`; the restarted main HTTP assistant endpoint returned the same mode.
- Verification: 15 backend tests passed, including Gemini success/fallback mocks; Vite production build passed; both desktop and mobile Playwright workflows passed against an isolated database.
- Main app restarted at http://127.0.0.1:8000. AGMARKNET uses a separate credential and is independent of Gemini.


## Historical price and live-data upgrade (19 December 2026)

- Actual historical and current-day OGD resource access verified HTTP 200 with supplied credential. Previous unavailable-history entries describe earlier development stages.
- Imported 422,733 observed rows (102 markets, five district areas, Dec 2001–Dec 2026), 37,660 rejected/duplicate; APMC names normalized; preserved raw export.
- Trained and selected Random Forest (validation WAPE 10.17%, held-out WAPE 12.45% versus seasonal naive 15.07%; 90.12% empirical test interval coverage). The old synthetic benchmark is excluded from the normal user interface.
- Genuine seasonal medians with explicit location, last reporting month and historical variation range provide reference estimates when market-level forecasts lack consecutive history. No synthetic fallback in the normal planner.
- Midpoints of published Telangana SLTC 2025–26 credit ranges replace arbitrary default observed-mode cost totals; actual expenses are editable and component shares illustrative.
- Updated live feed refresh, stale reporting, source provenance, Gemini plan-aware chat and general chat access, UI layout and responsive design. All final checks completed.

### Final verification of the observed-data upgrade

- Pytest: **17 passed**. Includes observed recommendations, explicit historical-reference fallback, data validation, general chat and Gemini mock response/fallback. Ruff: passed.
- Frontend: ESLint, TypeScript and Vite production build passed; two unit tests passed. Desktop and mobile Playwright end-to-end workflows passed twice, final run 2 passed in 49.8 s. Inspected both landing and recommendations screenshots; responsive market-table columns fit on phone screens. Test plans remain in an isolated database.
- All five district-centre sample profiles returned observed-data recommendations (Warangal, Karimnagar, Khammam, Nizamabad, Mahabubnagar). Main `/api/recommendations` HTTP 200 returned groundnut and maize in observed mode. Main coverage returned 422,733, 102, 5 and Random Forest usable.
- Main weather refresh: available with 7 days. Main market refresh: available, latest report 2026-12-19, 11 matching reports across paddy, maize and cotton at verification time. Missing chilli/groundnut current-day reports were correctly left blank. Main Gemini assistant returned `gemini`; separate live Telugu and no-plan English questions also returned `gemini`. Credentials were never printed; HTTPX URL logging is suppressed for query-parameter-key safety.
- Main application is running on http://127.0.0.1:8000 using the final production build.
- Remaining limitations: current-day market availability varies, paddy in the historical export ends November 2025, and sparse series may need a historical reference rather than a model forecast. Any cost proxy must be replaced with actual farmer expenditure to refine profit. Dry-chilli yield product basis requires farmer confirmation before ranking its observed-price profitability. Forecasts are uncertain; observed yield history has district reorganisation and last-year limitations. Docker configuration was updated but a container build remains untested locally.

## Replanning and sparse market forecast fix

- Plan Crops synchronizes the growing season with the sowing month and chooses the district-centre market when available. Edited plans display a refresh prompt before saving. Acreage, budget and suitability changes affect ranking and finance. The harvest price is determined by the crop, market history and forecast dates.
- When no crop meets all constraints, Recommendations still shows available harvest prices, cultivation costs, exclusion reasons and a land-allocation link when an affordable partial plan exists.
- Observed inference tries another eligible market in the same district for the same crop when the selected market lacks model-ready history. The result names the source market and carries an uncertainty penalty. Where no market qualifies, the planner uses a labelled historical seasonal estimate if supported by the data. Reference-market differences are uncalibrated.
- Verified 18 backend tests, two frontend unit tests, Ruff, ESLint, the TypeScript and Vite production build, and four Playwright tests across desktop and mobile. Restarted port 8000 and verified a Karimnagar maize plan returned an observed Random Forest reference forecast from Choppadandi.

## Additional crop screening

- Added 12 crop options to the bilingual Recommendations page. A first-pass screen uses Telangana sowing windows, crop seasons, broad soil groups and irrigation constraints. Users can inspect the full additional crop list and the conditions used.
- The original five crops use the observed-market planning pipeline. The other crops are screening-only until compatible regional price, yield and cost records are available. The app still covers the five configured Telangana areas.
- Backend suite: 19 passed. TypeScript and Vite production build passed. The updated replanning workflow passed on desktop and mobile Chrome against the restarted local site on port 8000.
