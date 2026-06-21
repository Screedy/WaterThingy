import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.containers import Container
from app.schemas.plants import ContainerOut

router = APIRouter(prefix="/containers", tags=["containers"])


@router.get("", response_model=list[ContainerOut])
def list_containers(db: Session = Depends(get_db)):
    stmt = select(Container).options(selectinload(Container.soil_mix))
    return db.scalars(stmt).all()


@router.get("/{container_id}", response_model=ContainerOut)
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
