import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth.deps import current_active_user, require_writer
from app.db.session import get_db
from app.integrations import trefle
from app.integrations.trefle import TrefleError, TrefleNotConfigured
from app.models.plants import PlantCareProfile, PlantSpecies, PlantTag
from app.schemas.plants import (
    SpeciesCreate,
    SpeciesDetail,
    SpeciesSummary,
    TagOut,
    TreflePlant,
    TrefleImportRequest,
)

router = APIRouter(prefix="/species", tags=["species"])


def _load_detail(db: Session, species_id: uuid.UUID) -> PlantSpecies:
    stmt = (
        select(PlantSpecies)
        .where(PlantSpecies.id == species_id)
        .options(selectinload(PlantSpecies.care_profile), selectinload(PlantSpecies.tags))
    )
    species = db.scalars(stmt).first()
    if species is None:
        raise HTTPException(status_code=404, detail="Species not found")
    return species


def _create_species(db: Session, payload: SpeciesCreate) -> PlantSpecies:
    species = PlantSpecies(
        common_name=payload.common_name,
        latin_name=payload.latin_name,
        family=payload.family,
        category=payload.category,
        notes=payload.notes,
    )
    if payload.care_profile is not None:
        species.care_profile = PlantCareProfile(**payload.care_profile.model_dump())
    if payload.tag_ids:
        species.tags = list(
            db.scalars(select(PlantTag).where(PlantTag.id.in_(payload.tag_ids))).all()
        )
    db.add(species)
    db.commit()
    return _load_detail(db, species.id)


# --- Literal paths first (before /{species_id}) ---
@router.get("/search", response_model=list[TreflePlant], dependencies=[Depends(require_writer)])
def search_trefle(q: str):
    try:
        return trefle.search(q)
    except TrefleNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except TrefleError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/tags", response_model=list[TagOut], dependencies=[Depends(current_active_user)])
def list_tags(db: Session = Depends(get_db)):
    return db.scalars(select(PlantTag)).all()


@router.post("/import", response_model=SpeciesDetail, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_writer)])
def import_species(payload: TrefleImportRequest, db: Session = Depends(get_db)):
    try:
        species_create = trefle.fetch_species(payload.trefle_id)
    except TrefleNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except TrefleError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return _create_species(db, species_create)


@router.get("", response_model=list[SpeciesSummary], dependencies=[Depends(current_active_user)])
def list_species(db: Session = Depends(get_db)):
    return db.scalars(select(PlantSpecies).order_by(PlantSpecies.common_name)).all()


@router.post("", response_model=SpeciesDetail, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require_writer)])
def create_species(payload: SpeciesCreate, db: Session = Depends(get_db)):
    return _create_species(db, payload)


@router.get("/{species_id}", response_model=SpeciesDetail, dependencies=[Depends(current_active_user)])
def get_species(species_id: uuid.UUID, db: Session = Depends(get_db)):
    return _load_detail(db, species_id)
