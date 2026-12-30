from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    district: str = Field(min_length=1, max_length=80)
    market: str = Field(min_length=1, max_length=80)
    village: str = Field(default="", max_length=100)
    acres: float = Field(gt=0, le=10000)
    sowing_date: date
    season: Literal["Kharif", "Rabi"]
    soil: Literal["Loam", "Red", "Black", "Sandy loam", "Clay", "Unknown"]
    irrigation: Literal["None", "Limited", "Assured"]
    water: Literal["Low", "Medium", "High"]
    budget: float = Field(ge=0, le=1000000000)
    risk: Literal["Low", "Medium", "High"]
    preferred: list[str] = Field(default_factory=list, max_length=5)
    mode: Literal["synthetic", "observed"] = "observed"
    nutrients: dict[str, float] = Field(default_factory=dict)
    previous_crop: str = Field(default="", max_length=100)
    seasonal_temperature: float | None = Field(default=None, ge=-10, le=60)
    seasonal_rainfall: float | None = Field(default=None, ge=0, le=10000)
    cost_overrides: dict[str, float] = Field(default_factory=dict)
    yield_overrides: dict[str, float] = Field(default_factory=dict)


class Calculation(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    acres: float = Field(ge=0, le=10000)
    price: float = Field(ge=0, le=1000000)
    yield_per_acre: float = Field(ge=0, le=10000)
    cost_per_acre: float = Field(ge=0, le=1000000)


class ProfitResult(BaseModel):
    total_yield: float
    revenue: float
    cost: float
    net_profit: float
    roi: float | None
    break_even: float | None
    loss: float


class PlanResponse(BaseModel):
    profile: Profile
    recommendations: list[dict]
    crops: list[dict]
    additional_crops: list[dict] = Field(default_factory=list)
    provenance: Literal["synthetic", "observed"]
    allocation: dict
    warnings: list[str]


class SaveRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    profile: Profile


class AllocationItem(BaseModel):
    crop: str
    acres: float = Field(ge=0, le=10000)


class AllocationRequest(BaseModel):
    profile: Profile
    items: list[AllocationItem] = Field(max_length=5)


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=4000)


class AssistantRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    profile: Profile | None = None
    language: Literal["en", "te"] = "en"
    history: list[ChatTurn] = Field(default_factory=list, max_length=10)
