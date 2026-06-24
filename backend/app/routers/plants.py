import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth.deps import current_active_user, current_garden_id, require_writer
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


def _load_detail(db: Session, plant_id: uuid.UUID, garden: uuid.UUID) -> PlantInstance:
    stmt = (
        select(PlantInstance)
        .where(PlantInstance.id == plant_id, PlantInstance.garden_id == garden)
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


def _check_container(db: Session, container_id, garden: uuid.UUID) -> None:
    if container_id is not None:
        c = db.get(Container, container_id)
        if c is None or c.garden_id != garden:
            raise HTTPException(status_code=400, detail="container_id does not exist in this garden")


@router.get("", response_model=list[PlantListItem], dependencies=[Depends(current_active_user)])
def list_plants(garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    stmt = (
        select(PlantInstance)
        .where(PlantInstance.garden_id == garden)
        .options(
            selectinload(PlantInstance.species),
            selectinload(PlantInstance.container).selectinload(Container.soil_mix),
        )
    )
    return db.scalars(stmt).all()


@router.get("/{plant_id}", response_model=PlantDetail, dependencies=[Depends(current_active_user)])
def get_plant(plant_id: uuid.UUID, garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    return _load_detail(db, plant_id, garden)


@router.post("", response_model=PlantDetail, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_writer)])
def create_plant(payload: PlantInstanceCreate, garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    """Create a plant instance in the active garden — i.e. assign a species to a pot."""
    if db.get(PlantSpecies, payload.plant_species_id) is None:
        raise HTTPException(status_code=400, detail="plant_species_id does not exist")
    _check_container(db, payload.container_id, garden)

    obj = PlantInstance(garden_id=garden, **payload.model_dump())
    db.add(obj)
    db.commit()
    return _load_detail(db, obj.id, garden)


@router.patch("/{plant_id}", response_model=PlantDetail, dependencies=[Depends(require_writer)])
def update_plant(plant_id: uuid.UUID, payload: PlantInstanceUpdate,
                 garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    obj = _load_detail(db, plant_id, garden)
    updates = payload.model_dump(exclude_unset=True)
    if "container_id" in updates:
        _check_container(db, updates["container_id"], garden)
    for key, value in updates.items():
        setattr(obj, key, value)
    db.commit()
    return _load_detail(db, obj.id, garden)


@router.delete("/{plant_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_writer)])
def delete_plant(plant_id: uuid.UUID, garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    obj = _load_detail(db, plant_id, garden)
    db.delete(obj)
    db.commit()
