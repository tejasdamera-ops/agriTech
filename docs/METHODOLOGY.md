# Planning methodology

## Agronomic screening

The engine checks the selected sowing season and month against broad Telangana planting windows. It screens soil categories, water availability and irrigation assurance, assigns rule penalties and excludes high-water crops without dependable irrigation and dry-season cultivation without irrigation. Base suitability is 100; unsupported season −55; out-of-window date −25; unknown soil −10; incompatible soil −30; insufficient water −18/−35; high-water crop without assured irrigation −35; Rabi without irrigation −35. Reported or historical seasonal temperature outside indicative range −15; seasonal rainfall below crop water need without irrigation −20. The weather context prorates 2021–2025 monthly historical temperature/rainfall means for the growing period, requiring at least three complete years per month before the planning year. Farmer-entered seasonal context overrides these means. Eligibility requires score ≥55 and no blocking rule. These are conservative planning heuristics derived from qualitative ICAR and PJT advisories and indicative FAO/TNAU environmental requirements. Water bands represent evapotranspiration demand from effective rainfall and irrigation combined, with extra field losses possible for flooded paddy. Soil, temperature, growing days and water bands require local agronomic validation. Optional previous-crop and soil nutrient values are recorded; a nutrient-fertilizer model is not implemented. Future seasonal weather remains uncertain.

## Yield and cost

Expected yields are the two-year state averages (kg/ha × 0.40468564224 ÷ 100). The conservative and optimistic multipliers are 0.75 and 1.15 respectively. They are sensitivity scenarios rather than probability intervals. Farmers can override yield or total cultivation expense for each crop. Costs default to synthetic reference budgets. Product definitions and district-level differences require validation for deployment.

## Finance

For acreage A, predicted price P INR/q, yield Y q/acre and cost C INR/acre:

- Total yield = A × Y
- Revenue = A × Y × P
- Total cost = A × C
- Net profit = Revenue − Total cost
- ROI = 100 × Net profit / Total cost, undefined at zero cost
- Break-even price = Total cost / Total yield, undefined at zero yield
- Potential loss = max(0, −Net profit)

Expected financials use point estimates. Pessimistic and optimistic combine price interval endpoints with corresponding yield scenarios. Prices, expenses and acreage are independently changeable in the what-if simulator; budget and land constraints are shown separately. No correlation assumptions are used to calculate statistical portfolio VaR.

## Heuristic risk (0–100)

Each component is normalized to [0,1] then multiplied by a maximum point weight: historical monthly price coefficient of variation / 0.25 (20); relative price interval width / 0.35 (20); relative difference between two historical annual yield values / 0.35 (15); ordinal water demand and shortage plus 0.25 normalized penalty when historical or reported climate is outside broad requirements (15); cost relative to available budget (15); pessimistic financial loss relative to cost (15). Scores below 35 are Low, 35–64 Medium, 65–100 High. Missing forecast returns Unknown. These weights are judgment-based, not calibrated probabilities. Historical climate and water act as weather-related vulnerability proxies; future weather and arrivals are explicitly excluded from oversupply prediction.

## Ranking

Full-acreage candidates must pass agronomic rules, have a usable price forecast and cost ≤ budget. Score = 0.35 × suitability + profit weight × clipped profitability + risk weight × (100 − risk). Profitability = clamp(50 + 0.5 × ROI, 0, 100). Risk weights Low 0.35, Medium 0.25, High 0.15; profit weight = 0.65 − risk weight. Sort descending and return at most three. These weights are transparent in `backend/planning.py` and can be changed. Unaffordable full-area crops may be considered in smaller allocations.

## Diversification

Enumerate allocations in twenty 5%-of-land units per crop, with fallow allowed, an individual crop cap of 65%, total budget and ordinal water constraints. Optimize expected net profit less investment-weighted heuristic risk (preference multiplier Low 0.15, Medium 0.08 and High 0.03). Low-risk users exclude High-risk crops. Compare against the most profitable feasible all-acre single crop. A diversified plan may return less expected profit and may leave land unplanted. Water units are relative planning categories (1, 2, 3) and must not be interpreted as volume. Customized allocations are checked independently.

## Weather and AI

Open-Meteo fetches district-centre current temperature, humidity, rain and seven-day values. Known district centres use stored approximate coordinates; others attempt geocoding. A cache reduces calls and errors return an unavailable state. An optional historical-weather view aggregates the prior calendar year's gridded reanalysis into monthly rainfall and temperature; this data is for context and is not a seasonal forecast or a training feature. Optional Gemini chat generates qualitative explanations from the farm planning context. All displayed numerical explanations are constructed deterministically from actual planner outputs. The template fallback works offline.
