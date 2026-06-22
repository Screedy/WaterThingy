import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.deps import current_active_user, require_writer
from app.db.session import get_db
from app.models.containers import SoilMix
from app.schemas.containers import SoilMixCreate, SoilMixOut, SoilMixUpdate

router = APIRouter(prefix="/soil-mixes", tags=["soil-mixes"])


@router.get("", response_model=list[SoilMixOut], dependencies=[Depends(current_active_user)])
def list_soil_mixes(db: Session = Depends(get_db)):
    return db.scalars(select(SoilMix)).all()


@router.get("/{soil_mix_id}", response_model=SoilMixOut, dependencies=[Depends(current_active_user)])
def get_soil_mix(soil_mix_id: uuid.UUID, db: Session = Depends(get_db)):
    obj = db.get(SoilMix, soil_mix_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Soil mix not found")
    return obj


@router.post("", response_model=SoilMixOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_writer)])
def create_soil_mix(payload: SoilMixCreate, db: Session = Depends(get_db)):
    obj = SoilMix(**payload.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


@router.patch("/{soil_mix_id}", response_model=SoilMixOut, dependencies=[Depends(require_writer)])
def update_soil_mix(soil_mix_id: uuid.UUID, payload: SoilMixUpdate, db: Session = Depends(get_db)):
    obj = db.get(SoilMix, soil_mix_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Soil mix not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(obj, key, value)
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/{soil_mix_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(require_writer)])
def delete_soil_mix(soil_mix_id: uuid.UUID, db: Session = Depends(get_db)):
    obj = db.get(SoilMix, soil_mix_id)
    if obj is None:
        raise HTTPException(status_code=404, detail="Soil mix not found")
    db.delete(obj)
    db.commit()
