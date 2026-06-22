import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.auth.deps import current_active_user, require_writer
from app.db.session import get_db
from app.models.containers import Container, SoilMix
from app.schemas.containers import ContainerCreate, ContainerOut, ContainerUpdate

router = APIRouter(prefix="/containers", tags=["containers"])


def _resolve_garden_id(db: Session, requested: uuid.UUID | None) -> uuid.UUID:
    """Pick the garden for a new container. Phase 1 has a single garden, so we
    default to it when unambiguous; otherwise the caller must specify."""
    garden_ids = list(db.execute(text("SELECT id FROM garden")).scalars().all())
    if requested is not None:
        if requested not in garden_ids:
            raise HTTPException(status_code=400, detail="garden_id does not exist")
        return requested
    if len(garden_ids) == 1:
        return garden_ids[0]
    if not garden_ids:
        raise HTTPException(status_code=400, detail="No garden exists; create one first.")
    raise HTTPException(status_code=400, detail="Multiple gardens exist; specify garden_id.")


@router.get("", response_model=list[ContainerOut], dependencies=[Depends(current_active_user)])
def list_containers(db: Session = Depends(get_db)):
    stmt = select(Container).options(selectinload(Container.soil_mix))
    return db.scalars(stmt).all()


@router.get("/{container_id}", response_model=ContainerOut, dependencies=[Depends(current_active_user)])
def get_container(container_id: uuid.UUID, db: Session = Depends(get_db)):
    stmt = (
        select(Container)
        .where(Container.id == container_id)
        .options(selectinload(Container.soil_mix))
    )
    container = db.scalars(stmt).first()
    if container is None:
        raise HTTPException(status_code=404, detail="Container not found")
    return container


@router.post("", response_model=ContainerOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_writer)])
def create_container(payload: ContainerCreate, db: Session = Depends(get_db)):
    data = payload.model_dump()
    garden_id = _resolve_garden_id(db, data.pop("garden_id"))

    soil_mix_id = data.get("soil_mix_id")
    if soil_mix_id is not None and db.get(SoilMix, soil_mix_id) is None:
        raise HTTPException(status_code=400, detail="soil_mix_id does not exist")

    obj = Container(garden_id=garden_id, **data)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/{container_id}", response_model=ContainerOut, dependencies=[Depends(require_writer)])
def update_container(container_id: uuid.UUID, payload: ContainerUpdate, db: Session = Depends(get_db)):
    obj = db.get(Container, container_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Container not found")
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("soil_mix_id") is not None and db.get(SoilMix, updates["soil_mix_id"]) is None:
        raise HTTPException(status_code=400, detail="soil_mix_id does not exist")
    for key, value in updates.items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/{container_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_writer)])
def delete_container(container_id: uuid.UUID, db: Session = Depends(get_db)):
    obj = db.get(Container, container_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Container not found")
    db.delete(obj)
    db.commit()
