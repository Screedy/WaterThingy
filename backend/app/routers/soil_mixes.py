import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import current_active_user, current_garden_id, require_writer
from app.db.session import get_db
from app.models.containers import SoilMix
from app.schemas.containers import SoilMixCreate, SoilMixOut, SoilMixUpdate

router = APIRouter(prefix="/soil-mixes", tags=["soil-mixes"])


def _get_in_garden(db: Session, soil_mix_id: uuid.UUID, garden: uuid.UUID) -> SoilMix:
    obj = db.get(SoilMix, soil_mix_id)
    if obj is None or obj.garden_id != garden:
        raise HTTPException(status_code=404, detail="Soil mix not found")
    return obj


@router.get("", response_model=list[SoilMixOut], dependencies=[Depends(current_active_user)])
def list_soil_mixes(garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    return db.scalars(select(SoilMix).where(SoilMix.garden_id == garden)).all()


@router.get("/{soil_mix_id}", response_model=SoilMixOut, dependencies=[Depends(current_active_user)])
def get_soil_mix(soil_mix_id: uuid.UUID, garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    return _get_in_garden(db, soil_mix_id, garden)


@router.post("", response_model=SoilMixOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_writer)])
def create_soil_mix(payload: SoilMixCreate, garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    obj = SoilMix(garden_id=garden, **payload.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/{soil_mix_id}", response_model=SoilMixOut, dependencies=[Depends(require_writer)])
def update_soil_mix(soil_mix_id: uuid.UUID, payload: SoilMixUpdate,
                    garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    obj = _get_in_garden(db, soil_mix_id, garden)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/{soil_mix_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_writer)])
def delete_soil_mix(soil_mix_id: uuid.UUID, garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    obj = _get_in_garden(db, soil_mix_id, garden)
    db.delete(obj)
    db.commit()
