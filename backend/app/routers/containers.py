import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.auth.deps import current_active_user, current_garden_id, require_garden_writer
from app.db.session import get_db
from app.models.containers import Container, SoilMix
from app.routers._garden import get_in_garden, require_fk_in_garden
from app.schemas.containers import ContainerCreate, ContainerOut, ContainerUpdate

router = APIRouter(prefix="/containers", tags=["containers"])


def _load_in_garden(db: Session, container_id: uuid.UUID, garden: uuid.UUID) -> Container:
    return get_in_garden(db, Container, container_id, garden, "Container",
                         options=(selectinload(Container.soil_mix),))


def _require_location(db: Session, location_id: uuid.UUID | None, garden: uuid.UUID) -> None:
    # Raw SQL because `location` has no ORM model yet (see require_fk_in_garden otherwise).
    if location_id and not db.execute(
        text("SELECT 1 FROM location WHERE id = :i AND garden_id = :g"), {"i": location_id, "g": garden}
    ).first():
        raise HTTPException(status_code=400, detail="location_id does not exist in this garden")


@router.get("", response_model=list[ContainerOut], dependencies=[Depends(current_active_user)])
def list_containers(garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    stmt = (
        select(Container)
        .where(Container.garden_id == garden)
        .options(selectinload(Container.soil_mix))
        .order_by(Container.name, Container.id)
    )
    return db.scalars(stmt).all()


@router.get("/{container_id}", response_model=ContainerOut, dependencies=[Depends(current_active_user)])
def get_container(container_id: uuid.UUID, garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    return _load_in_garden(db, container_id, garden)


@router.post("", response_model=ContainerOut, status_code=status.HTTP_201_CREATED)
def create_container(payload: ContainerCreate, garden: uuid.UUID = Depends(require_garden_writer), db: Session = Depends(get_db)):
    data = payload.model_dump()
    data.pop("garden_id", None)  # garden comes from the active-garden header, not the body
    require_fk_in_garden(db, SoilMix, data.get("soil_mix_id"), garden, "soil_mix_id")
    _require_location(db, data.get("location_id"), garden)

    obj = Container(garden_id=garden, **data)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/{container_id}", response_model=ContainerOut)
def update_container(container_id: uuid.UUID, payload: ContainerUpdate,
                     garden: uuid.UUID = Depends(require_garden_writer), db: Session = Depends(get_db)):
    obj = _load_in_garden(db, container_id, garden)
    updates = payload.model_dump(exclude_unset=True)
    if "soil_mix_id" in updates:
        require_fk_in_garden(db, SoilMix, updates["soil_mix_id"], garden, "soil_mix_id")
    _require_location(db, updates.get("location_id"), garden)
    for key, value in updates.items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/{container_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_container(container_id: uuid.UUID, garden: uuid.UUID = Depends(require_garden_writer), db: Session = Depends(get_db)):
    obj = _load_in_garden(db, container_id, garden)
    db.delete(obj)
    db.commit()
