import uuid

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

class SoilMix(Base):
    __tablename__ = "soil_mix"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str]
    description: Mapped[str | None]
    components: Mapped[str | None]
    drainage: Mapped[str | None] #TODO: check
    water_retention: Mapped[str | None]
    ph_min: Mapped[float | None]
    ph_max: Mapped[float | None]
    is_default: Mapped[bool] = mapped_column(default=False)
    notes: Mapped[str | None]


class Container(Base):
    __tablename__ = "container"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    garden_id: Mapped[uuid.UUID]
    location_id: Mapped[uuid.UUID | None]
    watering_zone_id: Mapped[uuid.UUID | None]
    soil_mix_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("soil_mix.id"))
    name: Mapped[str]
    container_type: Mapped[str | None]
    material: Mapped[str | None]
    volume_liters: Mapped[float | None]
    length_cm: Mapped[float | None]
    width_cm: Mapped[float | None]
    height_cm: Mapped[float | None]
    has_drainage: Mapped[bool | None]
    notes: Mapped[str | None]

    soil_mix: Mapped["SoilMix | None"] = relationship()