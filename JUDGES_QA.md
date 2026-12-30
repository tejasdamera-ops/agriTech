# Questions judges may ask

**Is it really AI?** Yes, a trained regression model forecasts monthly prices. We compare seasonal naive, ridge, Random Forest and XGBoost on chronological partitions. Suitability and risk themselves are explainable rules and formulas.

**What data is used?** The active system uses 422,733 cleaned actual AGMARKNET observations from the official OGD resource covering 102 markets in five Telangana district areas, December 2001–December 2026. Observed Random Forest test WAPE is 12.45%. Historical reference estimates are explicitly marked where market-specific forecasting is insufficient. Synthetic demo values are isolated legacy test fixtures. The published Telangana SLTC credit ranges are planning proxies for expenses, and farmers can enter actual costs.

**What prevents leakage?** Features look back from the forecast origin; target-year season and previous-year price are available at that origin. Training targets precede validation origins and validation targets precede test origins. Model selection uses validation only. Historical origins before calibration are unavailable for predictions.

**Why not the crop with largest profit?** A crop has to pass season, soil, irrigation and budget screens. Eligible crops are scored on crop suitability, clipped ROI and risk tolerance. High water requirements or a low budget can reduce the feasible set.

**Is the forecast interval a probability?** The band is the empirical 90th percentile of validation absolute relative errors. Its test coverage is reported. It is approximate, not a guaranteed range on actual prices. The risk score is a weighted heuristic rather than a calibrated probability.

**How is profit calculated?** Acres times yield per acre gives quintals. Multiplying by INR/quintal gives revenue. Subtract per-acre costs times acres. ROI divides profit by costs, and break-even price divides cost by yield. Zero denominators are handled as undefined.

**How does diversification work?** A discrete constrained search enumerates 5%-acreage increments. It respects the total land, budget, ordinal water, and 65% maximum crop share. It maximizes profit adjusted by heuristic risk penalty, permits fallow, and compares the best feasible single crop.

**Can the assistant hallucinate numbers?** Gemini receives real planner outputs, scenario calculations and available current reports. Numeric outputs are checked against the supplied context, with a grounded template fallback when checks fail. This check cannot prove every semantic claim, so the interface also displays the original calculations. General chat is available before planning; farm-specific profit needs a profile.

**Do you use weather and market arrivals for ML?** The live-weather view provides short-term district weather. We downloaded 9,130 genuine Open-Meteo daily reanalysis records covering five district centres (2021–2025) and use their monthly summaries in the agronomic suitability rules. The historical price export does not contain reliable arrivals, so weather and arrivals are not price-model features and oversupply is not asserted. Future observed-price training can evaluate these inputs.

**What makes it scalable?** Crop and district references, source registry, model artifacts by provenance, modular API and storage mean additional crop definitions and verified histories can be added without redesigning the planner. More markets, farmer-level data protection and agronomic field validation are required for real deployment.
