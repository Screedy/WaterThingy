import datetime, uuid

from sqlalchemy import Column, ForeignKey, Table, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.containers import Container

plant_species_tag = Table(
    "plant_species_tag",
    Base.metadata,
    Column("plant_species_id", ForeignKey("plant_species.id", ondelete="CASCADE"), primary_key=True),
    Column("plant_tag_id", ForeignKey("plant_tag.id", ondelete="CASCADE"), primary_key=True),
)

class PlantTag(Base):
    """ Plant Tag Model"""
    __tablename__ = "plant_tag"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str]
    tag_group: Mapped[str | None]
    color: Mapped[str | None]
    is_system: Mapped[bool] = mapped_column(default=False)


class PlantCareProfile(Base):
    __tablename__ = "plant_care_profile"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    plant_species_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plant_species.id"))
    sun_requirement: Mapped[str | None]
    water_requirement: Mapped[str | None]
    soil_moisture_preference: Mapped[str | None]
    soil_type: Mapped[str | None]
    ph_min: Mapped[float | None]
    ph_max: Mapped[float | None]
    temperature_min_c: Mapped[float | None]
    temperature_max_c: Mapped[float | None]
    frost_tolerant: Mapped[bool | None]
    growth_rate: Mapped[str | None]
    mature_height_cm: Mapped[int | None]
    mature_spread_cm: Mapped[int | None]
    spacing_cm: Mapped[int | None]
    fertilizing_notes: Mapped[str | None]
    pruning_notes: Mapped[str | None]
    harvest_notes: Mapped[str | None]
    care_notes: Mapped[str | None]
    source_name: Mapped[str | None]
    source_url: Mapped[str | None]
    source_confidence: Mapped[str | None]


class PlantSpecies(Base):
    __tablename__ = "plant_species"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    common_name: Mapped[str]
    latin_name:Mapped[str | None]
    family: Mapped[str | None]
    category: Mapped[str | None]
    notes: Mapped[str | None]
    image_url: Mapped[str | None]
    trefle_id: Mapped[int | None]

    care_profile: Mapped["PlantCareProfile | None"] = relationship(uselist=False)
    tags: Mapped[list["PlantTag"]] = relationship(secondary=plant_species_tag)


class PlantInstance(Base):
    __tablename__ = "plant_instance"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    garden_id: Mapped[uuid.UUID]
    plant_species_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("plant_species.id"))
    container_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("container.id"))
    name: Mapped[str | None]
    status: Mapped[str] = mapped_column(default="planned")
    planted_at: Mapped[datetime.date | None]
    germinated_at: Mapped[datetime.date | None]
    transplanted_at: Mapped[datetime.date | None]
    expected_harvest_start: Mapped[datetime.date | None]
    expected_harvest_end: Mapped[datetime.date | None]
    quantity: Mapped[int] = mapped_column(default=1)
    health_status: Mapped[str] = mapped_column(default="unknown")
    notes: Mapped[str | None]
    created_at: Mapped[datetime.datetime | None] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime.datetime | None] = mapped_column(server_default=func.now())

    species: Mapped["PlantSpecies"] = relationship()
    container: Mapped["Container | None"] = relationship()