import datetime, uuid

from pydantic import BaseModel, ConfigDict

class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class TagOut(ORMModel):
    id: uuid.UUID
    name: str
    tag_group: str | None = None
    color: str | None = None


class SoilMixOut(ORMModel):
    id: uuid.UUID
    name: str
    drainage: str | None = None
    water_retention: str | None = None


class ContainerOut(ORMModel):
    id: uuid.UUID
    name: str
    container_type: str | None = None
    soil_mix: SoilMixOut | None = None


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
    species: SpeciesSummary
    container: ContainerOut | None = None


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
    container: ContainerOut | None = None