import uuid
from typing import Literal

from pydantic import BaseModel

from app.schemas.base import ORMModel

# Enum values mirror the CHECK constraints in db/init/01_schema.sql.
Drainage = Literal["low", "medium", "high", "very_high"]
WaterRetention = Literal["low", "medium", "high", "unknown"]
SoilCategory = Literal["custom", "store_bought", "amended"]


class CompItem(BaseModel):
    name: str
    percent: float = 0
ContainerType = Literal[
    "pot", "balcony_box", "raised_bed", "greenhouse_bed",
    "outdoor_bed", "indoor_pot", "hydroponic_container", "other",
]


# --- Soil mix ---
class SoilMixSummary(ORMModel):
    id: uuid.UUID
    name: str
    drainage: Drainage | None = None
    water_retention: WaterRetention | None = None


class SoilMixOut(SoilMixSummary):
    description: str | None = None
    components: str | None = None
    category: SoilCategory | None = None
    brand: str | None = None
    product_url: str | None = None
    composition: list[CompItem] = []
    ph_min: float | None = None
    ph_max: float | None = None
    is_default: bool = False
    notes: str | None = None


class SoilMixCreate(BaseModel):
    name: str
    description: str | None = None
    components: str | None = None
    category: SoilCategory | None = None
    brand: str | None = None
    product_url: str | None = None
    composition: list[CompItem] = []
    drainage: Drainage | None = None
    water_retention: WaterRetention | None = None
    ph_min: float | None = None
    ph_max: float | None = None
    is_default: bool = False
    notes: str | None = None


class SoilMixUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    components: str | None = None
    category: SoilCategory | None = None
    brand: str | None = None
    product_url: str | None = None
    composition: list[CompItem] | None = None
    drainage: Drainage | None = None
    water_retention: WaterRetention | None = None
    ph_min: float | None = None
    ph_max: float | None = None
    is_default: bool | None = None
    notes: str | None = None


# --- Container ---
class ContainerSummary(ORMModel):
    id: uuid.UUID
    name: str
    container_type: ContainerType | None = None
    material: str | None = None
    volume_liters: float | None = None
    length_cm: float | None = None
    width_cm: float | None = None
    height_cm: float | None = None
    soil_mix: SoilMixSummary | None = None


class ContainerOut(ContainerSummary):
    garden_id: uuid.UUID
    location_id: uuid.UUID | None = None
    watering_zone_id: uuid.UUID | None = None
    material: str | None = None
    volume_liters: float | None = None
    length_cm: float | None = None
    width_cm: float | None = None
    height_cm: float | None = None
    has_drainage: bool | None = None
    notes: str | None = None


class ContainerCreate(BaseModel):
    name: str
    container_type: ContainerType | None = None
    material: str | None = None
    volume_liters: float | None = None
    length_cm: float | None = None
    width_cm: float | None = None
    height_cm: float | None = None
    has_drainage: bool | None = None
    notes: str | None = None
    soil_mix_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    # Optional: defaults to the sole garden when exactly one exists (Phase 1).
    garden_id: uuid.UUID | None = None


class ContainerUpdate(BaseModel):
    name: str | None = None
    container_type: ContainerType | None = None
    material: str | None = None
    volume_liters: float | None = None
    length_cm: float | None = None
    width_cm: float | None = None
    height_cm: float | None = None
    has_drainage: bool | None = None
    notes: str | None = None
    soil_mix_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
