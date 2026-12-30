# REST API

Run the backend and open [OpenAPI/Swagger](http://127.0.0.1:8000/docs). JSON endpoints are under `/api` and use the profile schema documented there.

| Method | Path | Function |
|---|---|---|
| GET | `/health` | Status and available models |
| GET | `/crops` | Crop reference data |
| GET | `/districts`, `/markets` | District/market combinations |
| GET | `/sources`, `/models` | Data provenance and actual evaluation |
| GET | `/history?crop=maize&district=Warangal&market=Warangal&mode=synthetic` | Monthly modal prices |
| GET | `/forecast?crop=maize&district=Warangal&market=Warangal&harvest=2027-10-01&as_of=2027-06-10&mode=synthetic` | Harvest forecast and interval |
| POST | `/recommendations` | Profile to full crop results, top ranks and suggested allocation |
| POST | `/suitability/{crop}`, `/yield/{crop}` | Profile to suitability or yield estimates |
| POST | `/risk` | Profile to crop risk factors |
| POST | `/profit`, `/scenario` | JSON acres, price, yield_per_acre, cost_per_acre to financials |
| POST | `/allocation` | Profile to allocation |
| POST | `/allocation/custom` | `{profile, items:[{crop, acres}]}` to constraints and financials |
| GET | `/weather/{district}` | Current/7-day weather with explicit unavailable result |
| GET | `/weather/{district}/history` | Previous calendar year monthly temperature and rainfall from Open-Meteo archive |
| POST | `/assistant` | `{profile, question, language}` to grounded answer |
| POST | `/plans` | `{name, profile}` recalculates and saves a snapshot |
| GET | `/plans`, `/plans/{id}` | Saved plans |

Example profile:

```json
{"district":"Warangal","market":"Warangal","acres":2,"sowing_date":"2027-06-10","season":"Kharif","soil":"Red","irrigation":"Limited","water":"Low","budget":65000,"risk":"Low","mode":"synthetic","preferred":[]}
```

`mode` is `synthetic` or `observed`; use only exact district/market names from the locations API. Validation and domain errors return HTTP 422; unknown crops/plans return 404. Forecast insufficiency is a valid response with null values and a warning. No client-supplied recommendation is accepted when saving a plan.
