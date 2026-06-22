import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth.deps import current_active_user, require_writer
from app.db.session import get_db
from app.models.containers import Container
from app.models.plants import PlantInstance, PlantSpecies
from app.schemas.plants import (
    PlantDetail,
    PlantInstanceCreate,
    PlantInstanceUpdate,
    PlantListItem,
)

router = APIRouter(prefix="/plants", tags=["plants"])


def _load_detail(db: Session, plant_id: uuid.UUID) -> PlantInstance:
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


@router.get("", response_model=list[PlantListItem], dependencies=[Depends(current_active_user)])
def list_plants(db: Session = Depends(get_db)):
    stmt = select(PlantInstance).options(
        selectinload(PlantInstance.species),
        selectinload(PlantInstance.container).selectinload(Container.soil_mix),
    )
    return db.scalars(stmt).all()


@router.get("/{plant_id}", response_model=PlantDetail, dependencies=[Depends(current_active_user)])
def get_plant(plant_id: uuid.UUID, db: Session = Depends(get_db)):
    return _load_detail(db, plant_id)


@router.post("", response_model=PlantDetail, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_writer)])
def create_plant(payload: PlantInstanceCreate, db: Session = Depends(get_db)):
    """Create a plant instance — i.e. assign a species to a pot (container)."""
    if db.get(PlantSpecies, payload.plant_species_id) is None:
        raise HTTPException(status_code=400, detail="plant_species_id does not exist")
    if payload.container_id is not None and db.get(Container, payload.container_id) is None:
        raise HTTPException(status_code=400, detail="container_id does not exist")

    obj = PlantInstance(**payload.model_dump())
    db.add(obj)
    db.commit()
    return _load_detail(db, obj.id)


@router.patch("/{plant_id}", response_model=PlantDetail, dependencies=[Depends(require_writer)])
def update_plant(plant_id: uuid.UUID, payload: PlantInstanceUpdate, db: Session = Depends(get_db)):
    obj = db.get(PlantInstance, plant_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Plant not found")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("container_id") is not None and db.get(Container, updates["container_id"]) is None:
        raise HTTPException(status_code=400, detail="container_id does not exist")
    for key, value in updates.items():
        setattr(obj, key, value)
    db.commit()
    return _load_detail(db, obj.id)


@router.delete("/{plant_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_writer)])
def delete_plant(plant_id: uuid.UUID, db: Session = Depends(get_db)):
    obj = db.get(PlantInstance, plant_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Plant not found")
    db.delete(obj)
    db.commit()
