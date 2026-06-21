import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.containers import Container
from app.models.plants import PlantInstance, PlantSpecies
from app.schemas.plants import PlantDetail, PlantListItem

router = APIRouter(prefix="/plants", tags=["plants"])


@router.get("", response_model=list[PlantListItem])
def list_plants(db: Session = Depends(get_db)):
    stmt = select(PlantInstance).options(
        selectinload(PlantInstance.species),
        selectinload(PlantInstance.container).selectinload(Container.soil_mix),
    )
    return db.scalars(stmt).all()


@router.get("/{plant_id}", response_model=PlantDetail)
def get_plant(plant_id: uuid.UUID, db: Session = Depends(get_db)):
    stmt = (
        select(PlantInstance)
        .where(PlantInstance.id == plant_id)
        .options(
            selectinload(PlantInstance.species).selectinload(PlantSpecies.care_profile),
            selectinload(PlantInstance.species).selectinload(PlantSpecies.tags),
            selectinload(PlantInstance.container).selectinload(Container.soil_mix),
        )
    )
    plant = db.scalars(stmt).first()
    if plant is None:
        raise HTTPException(status_code=404, detail="Plant not found")
    return plant
