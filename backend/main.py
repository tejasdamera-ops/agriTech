import logging
import os
import json
from contextlib import asynccontextmanager
from datetime import date
from dotenv import load_dotenv

load_dotenv()
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from ml.data import ROOT, CROPS
from backend import db
from backend.schemas import (
    Profile,
    Calculation,
    ProfitResult,
    PlanResponse,
    SaveRequest,
    AllocationRequest,
    AssistantRequest,
)
from backend.planning import (
    CROP_MAP,
    plan,
    profit,
    suitability,
    yield_estimate,
    custom_allocation,
    validate_profile,
)
from backend.forecast import forecast, metadata, load_bundle, yield_metadata
from backend.external import weather, historical_weather, assistant, live_mandi_prices

logging.basicConfig(level=logging.INFO)
# data.gov.in authenticates using a query parameter, so URL logging would disclose the key.
logging.getLogger("httpx").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app):
    db.initialize()
    yield


app = FastAPI(title="AgriPlan AI API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("AGRIPLAN_CORS", "http://localhost:5173,http://127.0.0.1:5173").split(
        ","
    ),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def calculate(profile):
    try:
        return plan(profile.model_dump(mode="json"))
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/health")
def health():
    return {"status": "ok", "models": metadata()}


@app.get("/api/crops")
def available_crops():
    return [{k: v for k, v in c.items() if k != "base_price"} for c in CROPS]


@app.get("/api/districts")
@app.get("/api/markets")
def regions():
    return db.locations()


@app.get("/api/sources")
def sources():
    entries = json.loads((ROOT / "data/sources.json").read_text(encoding="utf-8"))
    manifest = ROOT / "data/processed/import_metadata.json"
    if manifest.exists():
        m = json.loads(manifest.read_text(encoding="utf-8"))
        entries.append(
            {
                "name": "Imported observed market CSV",
                "url": m["source_url"],
                "accessed": m["import_date"],
                "license": m.get("license", "Verify original resource"),
                "coverage": m.get("coverage", "Telangana"),
                "status": f"Imported {m['accepted']} accepted records",
                "limitations": f"{m['rejected_or_duplicate']} rejected or duplicate records; importer supplied provenance.",
            }
        )
    return entries


@app.get("/api/models")
def model_details():
    return metadata()


@app.get("/api/coverage")
def data_coverage():
    manifest = ROOT / "data/processed/import_metadata.json"
    price_model = next((m for m in metadata() if m["provenance"] == "observed"), None)
    imported = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    return {
        "price_records": imported.get("accepted", 0),
        "first_date": imported.get("first_date"),
        "last_date": imported.get("last_date"),
        "markets": imported.get("markets"),
        "districts": imported.get("districts"),
        "price_model": price_model.get("selected") if price_model else None,
        "price_model_usable": bool(price_model and price_model.get("usable")),
    }


@app.get("/api/yield-model")
def yield_model_details():
    return yield_metadata()


@app.post("/api/recommendations", response_model=PlanResponse)
def recommendations(profile: Profile):
    return calculate(profile)


@app.get("/api/forecast")
def price_forecast(
    crop: str, district: str, market: str, harvest: date, as_of: date, mode: str = "observed"
):
    if mode not in ("synthetic", "observed") or crop not in CROP_MAP:
        raise HTTPException(422, "Invalid crop or data mode")
    return forecast(crop, district, market, harvest, as_of, mode)


@app.get("/api/history")
def history(crop: str, district: str, market: str, mode: str = "observed"):
    from ml.data import month_date

    if mode not in ("synthetic", "observed"):
        raise HTTPException(422, "Invalid data mode")
    _, series = load_bundle(mode)
    values = series.get((district, market, crop, mode), {})
    return {
        "provenance": mode,
        "items": [{"date": str(month_date(m)), "price": p} for m, p in sorted(values.items())],
    }


@app.post("/api/suitability/{crop}")
def suitable(crop: str, profile: Profile):
    if crop not in CROP_MAP:
        raise HTTPException(404, "Unknown crop")
    return suitability(CROP_MAP[crop], profile.model_dump(mode="json"))


@app.post("/api/yield/{crop}")
def yields(crop: str, profile: Profile):
    if crop not in CROP_MAP:
        raise HTTPException(404, "Unknown crop")
    data = profile.model_dump(mode="json")
    try:
        validate_profile(data)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return yield_estimate(CROP_MAP[crop], data)


@app.post("/api/risk")
def risk(profile: Profile):
    return [{"crop": c["crop"], **c["risk"]} for c in calculate(profile)["crops"]]


@app.post("/api/profit", response_model=ProfitResult)
@app.post("/api/scenario", response_model=ProfitResult)
def financials(values: Calculation):
    return profit(**values.model_dump())


@app.post("/api/allocation")
def allocation(profile: Profile):
    return calculate(profile)["allocation"]


@app.post("/api/allocation/custom")
def custom(values: AllocationRequest):
    result = calculate(values.profile)
    try:
        return custom_allocation(
            result["profile"], result["crops"], [i.model_dump() for i in values.items]
        )
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/api/weather/{district}")
def current_weather(district: str, refresh: bool = False):
    return weather(district, refresh=refresh)


@app.get("/api/mandi/live")
def mandi_live(refresh: bool = False):
    return live_mandi_prices(refresh=refresh)


@app.get("/api/weather/{district}/history")
def archive_weather(district: str):
    return historical_weather(district)


@app.post("/api/assistant")
def ask(request: AssistantRequest):
    result = calculate(request.profile) if request.profile is not None else None
    question = request.question.casefold()
    current_prices = (
        live_mandi_prices()
        if any(
            word in question
            for word in ("mandi", "market", "today", "current price", "మార్కెట్", "నేటి ధర")
        )
        else None
    )
    return assistant(
        request.question,
        result,
        request.language,
        [t.model_dump() for t in request.history],
        weather(result["profile"]["district"]) if result else None,
        current_prices,
    )


@app.post("/api/plans", status_code=201)
def save(request: SaveRequest):
    return {"id": db.save(request.name, calculate(request.profile))}


@app.get("/api/plans")
def saved():
    return db.list_plans()


@app.get("/api/plans/{plan_id}")
def saved_plan(plan_id: int):
    result = next((p for p in db.list_plans() if p["id"] == plan_id), None)
    if result is None:
        raise HTTPException(404, "Plan not found")
    return result


if (ROOT / "frontend/dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "frontend/dist", html=True), name="frontend")
