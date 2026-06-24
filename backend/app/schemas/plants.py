import datetime
import uuid
from typing import Literal

from pydantic import BaseModel

from app.schemas.base import ORMModel
from app.schemas.containers import ContainerSummary

# Enum values mirror the CHECK constraints in db/init/01_schema.sql.
Category = Literal[
    "herb", "vegetable", "fruit", "flower",
    "houseplant", "shrub", "tree", "succulent", "other",
]
InstanceStatus = Literal[
    "planned", "seeded", "germinating", "growing", "flowering",
    "fruiting", "harvested", "dormant", "dead", "removed",
]
HealthStatus = Literal[
    "unknown", "excellent", "good", "stressed", "sick", "dying", "dead",
]


# --- Read schemas ---
class TagOut(ORMModel):
    id: uuid.UUID
    name: str
    tag_group: str | None = None
    color: str | None = None


class CareProfileOut(ORMModel):
    sun_requirement: str | None = None
    water_requirement: str | None = None
    soil_moisture_preference: str | None = None
    ph_min: float | None = None
    ph_max: float | None = None
    temperature_min_c: float | None = None
    temperature_max_c: float | None = None
    frost_tolerant: bool | None = None
    growth_rate: str | None = None
    mature_height_cm: int | None = None
    mature_spread_cm: int | None = None
    spacing_cm: int | None = None
    fertilizing_notes: str | None = None
    pruning_notes: str | None = None
    harvest_notes: str | None = None
    care_notes: str | None = None
    source_name: str | None = None
    source_confidence: str | None = None


class SpeciesSummary(ORMModel):
    id: uuid.UUID
    common_name: str
    latin_name: str | None = None
    category: str | None = None
    image_url: str | None = None
    trefle_id: int | None = None


class SpeciesDetail(SpeciesSummary):
    family: str | None = None
    notes: str | None = None
    tags: list[TagOut] = []
    care_profile: CareProfileOut | None = None


class PlantListItem(ORMModel):
    id: uuid.UUID
    name: str | None = None
    status: str
    health_status: str
    quantity: int
    planted_at: datetime.date | None = None
    species: SpeciesSummary
    container: ContainerSummary | None = None


class PlantDetail(ORMModel):
    id: uuid.UUID
    name: str | None = None
    status: str
    health_status: str
    quantity: int
    planted_at: datetime.date | None = None
    germinated_at: datetime.date | None = None
    transplanted_at: datetime.date | None = None
    expected_harvest_start: datetime.date | None = None
    expected_harvest_end: datetime.date | None = None
    notes: str | None = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
    species: SpeciesDetail
    container: ContainerSummary | None = None


# --- Write schemas ---
class CareProfileCreate(BaseModel):
    sun_requirement: str | None = None
    water_requirement: str | None = None
    soil_moisture_preference: str | None = None
    soil_type: str | None = None
    ph_min: float | None = None
    ph_max: float | None = None
    temperature_min_c: float | None = None
    temperature_max_c: float | None = None
    frost_tolerant: bool | None = None
    growth_rate: str | None = None
    mature_height_cm: int | None = None
    mature_spread_cm: int | None = None
    spacing_cm: int | None = None
    fertilizing_notes: str | None = None
    pruning_notes: str | None = None
    harvest_notes: str | None = None
    care_notes: str | None = None
    source_name: str | None = None
    source_url: str | None = None
    source_confidence: str | None = None


class SpeciesCreate(BaseModel):
    common_name: str
    latin_name: str | None = None
    family: str | None = None
    category: Category | None = None
    notes: str | None = None
    image_url: str | None = None
    trefle_id: int | None = None
    care_profile: CareProfileCreate | None = None
    tag_ids: list[uuid.UUID] = []


class SpeciesUpdate(BaseModel):
    common_name: str | None = None
    latin_name: str | None = None
    family: str | None = None
    category: Category | None = None
    notes: str | None = None
    image_url: str | None = None
    care_profile: CareProfileCreate | None = None
    tag_ids: list[uuid.UUID] | None = None


class TagCreate(BaseModel):
    name: str
    tag_group: str | None = None
    color: str | None = None


class PlantInstanceCreate(BaseModel):
    plant_species_id: uuid.UUID
    container_id: uuid.UUID | None = None
    name: str | None = None
    status: InstanceStatus = "planned"
    planted_at: datetime.date | None = None
    germinated_at: datetime.date | None = None
    transplanted_at: datetime.date | None = None
    expected_harvest_start: datetime.date | None = None
    expected_harvest_end: datetime.date | None = None
    quantity: int = 1
    health_status: HealthStatus = "unknown"
    notes: str | None = None


class PlantInstanceUpdate(BaseModel):
    container_id: uuid.UUID | None = None
    name: str | None = None
    status: InstanceStatus | None = None
    planted_at: datetime.date | None = None
    germinated_at: datetime.date | None = None
    transplanted_at: datetime.date | None = None
    expected_harvest_start: datetime.date | None = None
    expected_harvest_end: datetime.date | None = None
    quantity: int | None = None
    health_status: HealthStatus | None = None
    notes: str | None = None


# --- Trefle import ---
class TreflePlant(BaseModel):
    """A candidate result from a Trefle search."""

    trefle_id: int
    common_name: str | None = None
    scientific_name: str | None = None
    family: str | None = None
    image_url: str | None = None


class TrefleImportRequest(BaseModel):
    trefle_id: int
