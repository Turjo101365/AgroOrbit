from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app import data

CropId = Literal["aman", "boro", "aus", "mustard", "mung", "wheat"]
Drop = Literal[0, 10, 20, 30, 40]
LandType = Literal["high", "medium-high", "medium-low", "low"]
Weights = list[float]


def _weights(v: list[float]) -> list[float]:
    if len(v) != 5 or any(w < 0 for w in v):
        raise ValueError("weights must be five numbers, none below zero")
    return v


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CropOut(ORM):
    id: str
    name_en: str
    name_bn: str
    early_slot: int
    late_slot: int
    length_slots: int
    water_need: str
    flood_tolerant: bool
    ph_min: float
    ph_max: float
    source: str


class ScoreRequest(BaseModel):
    weights: Weights = Field(default_factory=lambda: list(data.DEFAULT_WEIGHTS))
    drop: Drop = 0
    plot_id: int | None = None
    check_weights = field_validator("weights")(_weights)


class PlaceRequest(BaseModel):
    crops: list[CropId] = Field(min_length=1, max_length=6)


class MarginRequest(BaseModel):
    rotation_id: str | None = None
    crops: list[CropId] | None = None
    weights: Weights = Field(default_factory=lambda: list(data.DEFAULT_WEIGHTS))
    safe_line: float = Field(data.SAFE_LINE, ge=0, le=100)
    check_weights = field_validator("weights")(_weights)


class PlotIn(BaseModel):
    name_en: str = Field(min_length=1, max_length=60)
    name_bn: str = Field("", max_length=60)
    area_ha: float = Field(gt=0, lt=1000)
    land_type: LandType = "medium-high"
    outline: list[list[float]] = Field(default_factory=list)
    irrigation: bool = False


class SoilOut(ORM):
    id: int
    plot_id: int
    photo_path: str | None
    ph: float | None
    organic_carbon: float | None
    texture: str | None
    read_by: str
    confirmed: bool
    created_at: datetime


class PlotOut(ORM):
    id: int
    name_en: str
    name_bn: str
    area_ha: float
    land_type: str
    outline: list
    irrigation: bool
    is_sample: bool
    created_at: datetime
    soil_reports: list[SoilOut] = []


Texture = Literal["sand", "loamy sand", "sandy loam", "loam", "silt loam", "clay loam", "silty clay", "clay"]


class SoilPatch(BaseModel):
    ph: float | None = Field(None, ge=3.5, le=9.5)
    organic_carbon: float | None = Field(None, ge=0, le=10)
    texture: Texture | None = None
    confirmed: bool | None = None


class PlanIn(BaseModel):
    plot_id: int | None = None
    crops: list[CropId] = Field(min_length=1, max_length=6)
    weights: Weights = Field(default_factory=lambda: list(data.DEFAULT_WEIGHTS))
    check_weights = field_validator("weights")(_weights)


class PlanOut(ORM):
    id: int
    plot_id: int | None
    crops: list
    weights: list
    created_at: datetime


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    language: Literal["en", "bn"] | None = None
    weights: Weights = Field(default_factory=lambda: list(data.DEFAULT_WEIGHTS))
    plot_id: int | None = None
    check_weights = field_validator("weights")(_weights)


class ProposeRequest(BaseModel):
    plot_id: int | None = None
    land_type: LandType | None = None
    history: list[CropId] = Field(default_factory=list, max_length=2)
    drop: Drop | None = None  # None: one plan for all rain scenarios; a value: optimise for that drop
    max_crops_per_year: int = Field(2, ge=1, le=3)  # optional; the farmer may raise it to 3
    policy: Literal["dqn", "double_dqn", "ppo", "offline", "best"] = "best"  # accepted for old clients; ignored


class YieldRequest(BaseModel):
    district: str = Field(min_length=2, max_length=40)
    crop: CropId
