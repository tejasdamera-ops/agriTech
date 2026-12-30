import os
from datetime import date
from pathlib import Path

os.environ["AGRIPLAN_DB"] = "sqlite:///" + str(Path("tests/test.sqlite3").resolve())
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.planning import plan, profit, custom_allocation
from backend.forecast import forecast
from ml.data import clean_csv, load_monthly, ROOT, month_index
from ml.train import features, observations
from backend.climate import seasonal_context

PROFILE = dict(
    district="Warangal",
    market="Warangal",
    acres=5,
    sowing_date="2027-06-10",
    season="Kharif",
    soil="Loam",
    irrigation="Assured",
    water="High",
    budget=450000,
    risk="Medium",
    mode="synthetic",
)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_profit_units_and_zero():
    result = profit(2, 2000, 20, 25000)
    assert result == dict(
        total_yield=40, revenue=80000, cost=50000, net_profit=30000, roi=60, break_even=1250, loss=0
    )
    assert profit(0, 0, 0, 0)["roi"] is None
    assert profit(2, 0, 0, 1)["loss"] == 2
    with pytest.raises(ValueError):
        profit(1, -1, 1, 1)


def test_additional_crops_match_season_and_soil():
    from backend.planning import additional_crop_options

    options = additional_crop_options({**PROFILE, "soil": "Red"})
    assert len(options) == 12
    matches = {c["name"] for c in options if c["matches"]}
    assert "Pearl millet (bajra)" in matches
    assert "Chickpea (chana)" not in matches
    assert "Soybean" not in matches


def test_ranking_and_allocation():
    r = plan(PROFILE)
    ranked = r["recommendations"]
    assert len(ranked) == 3
    assert [c["score"] for c in ranked] == sorted([c["score"] for c in ranked], reverse=True)
    assert all(
        c["suitability"]["eligible"] and c["affordable"] and 0 <= c["risk"]["score"] <= 100
        for c in ranked
    )
    a = r["allocation"]
    assert sum(i["acres"] for i in a["items"]) + a["fallow_acres"] == pytest.approx(
        PROFILE["acres"]
    )
    assert a["cost"] <= PROFILE["budget"]
    assert a["water_units"] <= PROFILE["acres"] * 3
    assert all(i["acres"] <= 3.25 for i in a["items"])
    assert custom_allocation(PROFILE, r["crops"], a["items"])["feasible"]
    assert not custom_allocation(PROFILE, r["crops"], [{"crop": ranked[0]["crop"], "acres": 5}])[
        "feasible"
    ]


def test_low_irrigation_and_budget():
    r = plan(
        {
            **PROFILE,
            "acres": 2,
            "water": "Low",
            "irrigation": "Limited",
            "budget": 65000,
            "risk": "Low",
        }
    )
    assert r["recommendations"]
    assert all(c["crop"] not in ("paddy", "chilli") for c in r["recommendations"])
    assert not plan({**PROFILE, "budget": 0})["recommendations"]
    observed = plan({**PROFILE, "mode": "observed"})
    assert observed["recommendations"]
    assert all(c["forecast"]["provenance"] == "observed" for c in observed["crops"])
    assert not plan(
        {**PROFILE, "season": "Rabi", "sowing_date": "2026-12-20", "irrigation": "None"}
    )["recommendations"]


def test_seasonal_context():
    climate = seasonal_context("Warangal", date(2027, 6, 10), 110)
    assert climate is not None and climate["period"] == "2021–2025"
    assert 15 < climate["temperature"] < 40 and climate["rainfall"] > 0
    assert seasonal_context("Unknown district", date(2027, 6, 10), 110) is None


def test_inference_and_historical_leakage():
    f = forecast("maize", "Warangal", "Warangal", date(2027, 10, 1), date(2027, 6, 10))
    assert f["provenance"] == "synthetic" and 0 < f["lower"] <= f["price"] <= f["upper"]
    assert all(date.fromisoformat(i["date"]) <= date(2026, 11, 1) for i in f["history"])
    assert (
        forecast("maize", "not found", "not found", date(2027, 10, 1), date(2027, 6, 10))["price"]
        is None
    )
    assert (
        forecast("maize", "Warangal", "Warangal", date(2018, 10, 1), date(2018, 6, 1))["price"]
        is None
    )
    values = {i: 100 + i for i in range(30)}
    x = features(values, 15, 21)
    values[21] = 999999
    assert x == features(values, 15, 21)
    series = load_monthly(ROOT / "data/demo/market_prices.csv")
    end = month_index(date(2020, 1, 1))
    rows = observations(series, end - 3, end - 1, end)
    assert rows


def test_import(tmp_path):
    src = tmp_path / "in.csv"
    out = tmp_path / "out.csv"
    src.write_text(
        "date,state,district,market,commodity,modal_price,min_price,max_price,variety\n2025-01-01,Telangana,Warangal,Warangal,Maize,20,18,22,Common\n2025-01-01,Telangana,Warangal,Warangal,Maize,20,18,22,Common\n2025-01-02,Telangana,Warangal,Warangal,Maize,-1,1,3,Common\n",
        encoding="utf-8",
    )
    result = clean_csv(src, out, "observed", "kg")
    assert result["accepted"] == 1 and result["rejected_or_duplicate"] == 2
    assert list(load_monthly(out).values())[0] == {month_index(date(2025, 1, 1)): 2000}


def test_api_and_saved(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert client.get("/api/health").status_code == 200
    assert len(client.get("/api/crops").json()) == 5
    result = client.post("/api/recommendations", json=PROFILE)
    assert result.status_code == 200, result.text
    assert client.post("/api/recommendations", json={**PROFILE, "acres": -1}).status_code == 422
    assert (
        client.post(
            "/api/recommendations", json={**PROFILE, "sowing_date": "9999-12-31"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/profit",
            json={"acres": 2, "price": 2000, "yield_per_acre": 20, "cost_per_acre": 25000},
        ).json()["net_profit"]
        == 30000
    )
    saved = client.post("/api/plans", json={"profile": PROFILE, "name": "Test profile"})
    assert saved.status_code == 201
    assert client.get("/api/plans/" + str(saved.json()["id"])).json()["name"] == "Test profile"
    assert client.get("/openapi.json").status_code == 200
    answer = client.post(
        "/api/assistant",
        json={"profile": PROFILE, "question": "What if prices fall?", "language": "te"},
    )
    assert answer.status_code == 200 and "20%" in answer.json()["answer"]


def test_weather_failure(client, monkeypatch):
    import httpx
    from backend import external

    external.weather_cache.clear()

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(external.httpx, "get", offline)
    r = client.get("/api/weather/Warangal")
    assert r.status_code == 200 and r.json()["available"] is False


def test_weather_archive(client, monkeypatch):
    from backend import external
    import httpx

    external.history_cache.clear()

    def archived(url, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={
                "daily": {
                    "time": ["2025-01-01", "2025-01-02", "2025-02-01"],
                    "temperature_2m_mean": [20, 22, 25],
                    "precipitation_sum": [3, 5, 0],
                }
            },
        )

    monkeypatch.setattr(external.httpx, "get", archived)
    result = client.get("/api/weather/Warangal/history").json()
    assert result["available"] and result["months"][0] == {
        "month": "2025-01",
        "temperature": 21.0,
        "rainfall": 8.0,
        "days": 2,
    }


def test_gemini_grounded_chat(monkeypatch):
    import httpx
    from backend import external
    from backend.planning import plan

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    result = plan(PROFILE)

    def respond(url, **kwargs):
        assert kwargs["headers"]["x-goog-api-key"] == "test-key"
        assert "synthetic" in str(kwargs["json"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "Consider crop suitability and water availability."}]
                        }
                    }
                ]
            },
        )

    monkeypatch.setattr(external.httpx, "post", respond)
    answer = external.assistant("What if prices fall?", result, "en")
    assert answer["mode"] == "gemini" and "water availability" in answer["answer"]

    def offline(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(external.httpx, "post", offline)
    assert external.assistant("What if prices fall?", result, "en")["mode"].startswith("offline")


def test_observed_model_and_sparse_market_reference():
    from backend.forecast import forecast

    p = plan(
        {
            **PROFILE,
            "mode": "observed",
            "acres": 2,
            "budget": 65000,
            "irrigation": "Limited",
            "water": "Low",
        }
    )
    assert p["recommendations"] and p["provenance"] == "observed"
    assert all(crop["forecast"]["provenance"] == "observed" for crop in p["crops"])
    assert all("SLTC" in crop["cost_source"] for crop in p["crops"])
    reference = forecast(
        "paddy", "Warangal", "Warangal", date(2027, 10, 1), date(2027, 6, 10), "observed"
    )
    assert reference["estimate_type"] == "historical_reference"
    assert reference["price"] > 0 and reference["price_scope"] and reference["as_of"]
    assert reference["lower"] <= reference["price"] <= reference["upper"]
    missing = forecast(
        "maize", "Unknown", "Unknown", date(2027, 10, 1), date(2027, 6, 10), "observed"
    )
    assert missing["price"] is None


def test_new_plan_inputs_and_same_district_reference(client):
    initial = {
        **PROFILE,
        "mode": "observed",
        "acres": 2,
        "budget": 65000,
        "irrigation": "Limited",
        "water": "Low",
    }
    first = client.post("/api/recommendations", json=initial).json()
    changed = client.post("/api/recommendations", json={**initial, "acres": 10}).json()
    assert first["recommendations"] and not changed["recommendations"]
    maize = next(c for c in changed["crops"] if c["crop"] == "maize")
    first_maize = next(c for c in first["crops"] if c["crop"] == "maize")
    assert maize["forecast"]["price"] == first_maize["forecast"]["price"]
    assert maize["finance"]["expected"]["cost"] > first_maize["finance"]["expected"]["cost"]
    assert not maize["affordable"]
    rabi = client.post(
        "/api/recommendations",
        json={**initial, "season": "Rabi", "sowing_date": "2026-12-20", "water": "Medium"},
    ).json()
    assert rabi["recommendations"]
    rabi_maize = next(c for c in rabi["crops"] if c["crop"] == "maize")
    assert rabi_maize["forecast"]["harvest_date"] != first_maize["forecast"]["harvest_date"]
    assert rabi_maize["forecast"]["price"] != first_maize["forecast"]["price"]
    reference = forecast(
        "maize", "Karimnagar", "Karimnagar", date(2027, 9, 28), date(2027, 6, 10), "observed"
    )
    assert reference["estimate_type"] == "model_forecast" and reference["reference_market"]
    assert reference["price_scope"] in ("Choppadandi, Karimnagar", "Husnabad, Karimnagar")
    assert reference["price"] > 0 and reference["provenance"] == "observed"
    assert all(date.fromisoformat(p["date"]) <= date(2026, 11, 1) for p in reference["history"])


def test_general_chat_without_plan(client, monkeypatch):
    from backend import external

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def respond(key, model, system, contents):
        assert "No farm plan selected" in str(contents)
        return "Prepare the field carefully and check soil moisture before sowing."

    monkeypatch.setattr(external, "_gemini", respond)
    r = client.post(
        "/api/assistant", json={"question": "How to prepare my field?", "language": "en"}
    )
    assert r.status_code == 200 and r.json()["mode"] == "gemini"
