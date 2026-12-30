# Data sources and provenance

Research updated 19 December 2026. The machine-readable registry is `data/sources.json`.

| Source | Coverage and use | Status and license |
|---|---|---|
| [AGMARKNET / OGD catalog](https://data.gov.in/catalog/current-daily-price-various-commodities-various-markets-mandi) and [variety-wise resource](https://data.gov.in/resource/variety-wise-daily-market-prices-data-commodity) | Daily wholesale market prices, varieties, min/max/modal | Verified through data.gov.in historical and current APIs; 422,733 processed observations. Government Open Data License–India subject to resource terms. |
| [Telangana Socio Economic Outlook 2026 Fig. 5.15](https://www.telangana.gov.in/wp-content/uploads/2026/08/Socio-Economic-Outlook-2026.pdf#page=88) | State-level two-year reported yield values | Values transcribed and converted; government publication, reuse terms unverified. |
| [Telangana Crop Estimation Survey](https://ecostat.telangana.gov.in/crop_estimation_survey.html) | District/state crop cutting surveys | Reference only; no district records obtained. |
| [ICAR Telangana Kharif 2025](https://icar.gov.in/sites/default/files/2025-10/ICAR-En-Kharif-Agro-Advisories-for-Farmers-2025.pdf#page=259) and [PJT agricultural university advisory](https://www.pjtau.edu.in/files/amadvise/2024/pjtsau-weather-bulletin-2024-052.pdf#page=9) | Sowing and irrigation guidance, maize and paddy durations | Government/university public guidance; exact reuse terms unverified. |
| [FAO indicative crop water needs](https://www.fao.org/4/S2022E/s2022e07.htm) | Broad water guidance and drought sensitivity | Reference; country, crop variety, irrigation method and soil affect actual demand. |
| [Government Agricultural Statistics at a Glance 2022](https://desagri.gov.in/wp-content/uploads/2023/05/Agricultural-Statistics-at-a-Glance-2022.pdf#page=147) | National historic cost of production, A2+FL | Reference only; figures per quintal do not directly support a current Telangana per-acre expense breakdown. |
| [Open-Meteo forecast](https://open-meteo.com/en/docs), [historical weather](https://open-meteo.com/en/docs/historical-weather-api) | Seven-day district weather and 2021–2025 historical gridded reanalysis for five district centres | CC BY 4.0 data, free non-commercial API subject to usage terms. 9,130 daily records downloaded and 300 monthly summaries stored on 18 Dec 2026. Historical data informs agronomic suitability only, not the synthetic price model. |
| [DES district Area-Production-Yield](https://data.desagri.gov.in/website/crops-apy-report-web) via [GitHub mirror](https://github.com/codeMaster-2004/Analying-Crop-Production-Across-India) | 2,523 observed Telangana-region district rows, 5 crops, Kharif/Rabi, 1997–2019; trains the district yield model | Downloaded 19 Dec 2026 by `scripts/download_apy.py`; SHA-256 in `data/raw/apy_telangana.json`. GODL–India (verify on DES); mirror unofficial and unverified. Units: tonnes (rice milled), cotton lint bales; the model uses unit-free ratios. |
| [Open-Meteo historical](https://open-meteo.com/en/docs/historical-weather-api) long series | 76,968 daily records, 9 district centres, 1997–2020 (mean/max temperature, rain, ET0) for yield-model weather features | CC BY 4.0. `scripts/download_weather_history.py`; `data/raw/weather_daily_history.json`. |
| Project demonstration generator | Five illustrative market names, five crops, deterministic monthly synthetic values Jan 2010–Nov 2026 | Synthetic. No real market observations, arrivals or expense receipts. |

## Yield figures used

Source is the Telangana state publication, Figure 5.15, kg/hectare. 1 acre = 0.40468564224 ha; 1 quintal = 100 kg. The planner takes the mean of two years after conversion. The crop product must match the actual marketed commodity, especially paddy versus rice, cotton kapas versus lint and dry versus green chilli. Chilli statistics do not specify dry-product basis in the excerpt, so verify product basis and override its yield before actual use.

| Crop | 2023–24 kg/ha | 2024–25 kg/ha |
|---|---:|---:|
| Paddy | 5,458 | 5,527 |
| Maize | 5,671 | 5,860 |
| Cotton (kapas) | 1,449 | 1,668 |
| Groundnut | 2,450 | 2,106 |
| Chillies | 2,937 | 3,726 |

## Import genuine prices

Download the relevant authorized public AGMARKNET or OGD export. `scripts/download_ogd.py` supports a configured data.gov.in resource ID and `AGMARKNET_API_KEY` (user-provided via `.env`); a current daily resource alone may lack sufficient historical coverage. Download using:

```bash
python scripts/download_ogd.py --resource-id RESOURCE_UUID --output data/raw/ogd.csv
python -m ml.data --input data/raw/ogd.csv --source-url https://data.gov.in/resource/variety-wise-daily-market-prices-data-commodity --unit quintal
python -m ml.train --observed
python -m backend.db
```

Expected headers (case and spaces normalized) `date` or `arrival_date`, `state`, `district`, `market`, `crop` or `commodity`, `variety` (optional), `min_price`, `max_price`, `modal_price`, `arrivals` (optional). Units must be explicitly confirmed. `--unit kg` multiplies by 100, `--unit tonne` divides by 10. Same day/market/crop/variety duplicate records are removed; invalid or impossible values rejected; no interpolation of missing months. Monthly medians combine reported varieties. Review grade/variety continuity before use. The import manifest contains URL, date and row counts. The observed model requires at least 60 distinct calendar months with adequate consecutive history; failed fit leaves observed predictions unavailable. Restart the app after import and select observed mode in the planner.

Observed mode uses editable midpoints of [Telangana SLTC FY 2025–26 Scale of Finance](https://telanganaslbc.com/wp-content/uploads/SLTC%20Proceedings%20for%20FY%202025-26.pdf), pages 4–6, as crop investment proxies. Credit norms do not measure actual farm expenses. Breakdown shares remain illustrative; farmer override determines the total. The historical market archive and published credit norms are distinct datasets.

## Recorded historical weather

`data/raw/weather_daily.csv` and `data/processed/weather_monthly.csv` contain actual Open-Meteo gridded reanalysis for Warangal, Karimnagar, Khammam, Nizamabad and Mahabubnagar, daily mean air temperature and precipitation for 2021–2025. They were retrieved by `python -m scripts.download_weather`. Each district has 1,826 daily records (including 2024 leap day). Monthly summaries contain observed record counts, mean temperature, precipitation sum and provenance. District-centre reanalysis is approximate. Suitability computes past calendar-month climate means over the crop growing period using at least three completed years of data, prorated for partial months; this is historical context rather than a forecast of future weather.


## Active observed market archive

Additional crop screening uses broad categories informed by the [ICAR India crop calendar](https://www.icar.gov.in/sites/default/files/Circulars/India_BRICS_Agriculture_Report.pdf#page=6), the CRIDA Telangana plans for [Mahabubnagar](https://icar-crida.res.in/CP/Telangana/AP8-Mahabubnagar%2031.1.11.pdf), [Karimnagar](https://icar-crida.res.in/CP/Telangana/AP15-Karimnagar%2031.1.2011.pdf) and [Adilabad](https://icar-crida.res.in/CP/Telangana/AP4-Adilabad%2031.1.2011.pdf), and the [ICAR Telangana Rabi advisory](https://en.vikaspedia.in/viewcontent/agriculture/crop-production/tips-for-farmers/icar-agri-advisory-for-rabi-2021-22/icar-rabi-season-agro-advisory-for-telangana). Soil groups and irrigation thresholds are indicative screening rules. The additional crops have no bundled price, yield or cost series.

- Source: official OGD historical resource `35985678-0d79-46b4-9ed6-6f13308a1d24`, verified HTTP 200 on 19 Dec 2026. Raw export `data/raw/ogd_telangana.csv` has 460,393 records. Normalization and quality checks retained 422,733, removed 37,660 duplicate/invalid/outlier rows. APMC suffix normalized to market name within the same district, with original export preserved. No synthetic price observations were merged.
- Coverage: 2001-12-20 through 2026-12-18, 102 market names across five district areas. Crop counts: maize 92,105; cotton 74,092; paddy 218,600; groundnut 29,723; dry chilli 8,213. Paddy history ends in November 2025 in this export.
- Train via `python -m ml.train --observed` after `python -m ml.data --input data/raw/ogd_telangana.csv --source-url https://data.gov.in/resource/variety-wise-daily-market-prices-data-commodity --unit quintal --license "Government Open Data License India" --min-months 0`. Sparse reporting remains in the archive; training requires adequate consecutive records at a forecast origin. The model is bound to the source SHA-256.
- Exact-market model forecasts require recent data and usable lags. Sparse markets or dates use a separately identified same-month historical median (at least three reported seasons in five years; range is observed spread), first consulting the selected market, then district and five-district regional reference. References cannot be used when data are older than 18 months. No imputed prices or synthetic data are used.
- Current-day resource `9ef84268-d588-465a-a308-a864a43d0070` verified HTTP 200; the app displays each crop's latest report date and only actual reports, with stale-cache warnings on failed refreshes.
- `data/cost_benchmarks.json` records the published 2025–26 credit range for each crop and irrigation basis, not a measured expense dataset.
