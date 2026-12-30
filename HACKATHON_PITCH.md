# AgriPlan AI hackathon pitch

**Problem.** Farmers can plant based on today's prices, but sell months later. A profitable-looking crop may need more water, cost more than the farmer can afford, or lose value by harvest.

**Solution.** AgriPlan AI combines an ML market price model with agronomic screening, historical state yield figures, editable costs, downside scenarios and a transparent risk score. It helps farmers compare sowing choices early and explore a feasible crop mix in Telangana.

**What is implemented.** Five crops, two interface languages, farmer input, 11 dashboard views, XGBoost/RF/ridge versus seasonal naive, profit calculator, explainable ranking, constrained land allocation, optional live weather and a grounded assistant, saved SQLite plans and transparent model metrics.

**Evidence.** The active Random Forest price model was trained on 422,733 validated historical AGMARKNET observations across 102 market names, spanning 2001–2026. Chronological held-out test WAPE is 12.45%, compared with 15.07% for seasonal naive. State yield statistics, district yield history and weather inform screening. Costs are editable proxies anchored to published Telangana SLTC 2025–26 crop-credit norms.

**Impact.** The tool can help explain what makes a crop a feasible choice, quantify downside exposure and show how acreage and budget constrain alternatives. The long-term objective is to empower farmers with credible localized information and reduce avoidable investment risk.

**Next step.** Expand and refresh official market records, district yield series and measured farm cost data, perform independent validation with agricultural extension staff and test practical usability in Telugu with local farmers.
