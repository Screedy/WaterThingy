import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

# Species is a shared, cross-garden catalog (not garden-scoped), so its mutations are gated
# on any authenticated user rather than a per-garden role — contributing/importing a species
# doesn't touch any garden's data.
from app.auth.deps import current_active_user
from app.db.session import get_db
from app.integrations import trefle
from app.integrations.trefle import TrefleError, TrefleNotConfigured
from app.models.plants import PlantCareProfile, PlantInstance, PlantSpecies, PlantTag
from app.schemas.plants import (
    SpeciesCreate,
    SpeciesDetail,
    SpeciesSummary,
    SpeciesUpdate,
    TagCreate,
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
        image_url=payload.image_url,
        trefle_id=payload.trefle_id,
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
@router.get("/search", response_model=list[TreflePlant], dependencies=[Depends(current_active_user)])
def search_trefle(q: str):
    try:
        return trefle.search(q)
    except TrefleNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except TrefleError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.get("/tags", response_model=list[TagOut], dependencies=[Depends(current_active_user)])
def list_tags(db: Session = Depends(get_db)):
    return db.scalars(select(PlantTag).order_by(PlantTag.name)).all()


@router.post("/tags", response_model=TagOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(current_active_user)])
def create_tag(payload: TagCreate, db: Session = Depends(get_db)):
    tag = PlantTag(name=payload.name, tag_group=payload.tag_group, color=payload.color)
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


@router.get("/preview", response_model=SpeciesCreate, dependencies=[Depends(current_active_user)])
def preview_species(trefle_id: int):
    """Fetch + map a Trefle plant for previewing, without writing to the DB."""
    try:
        return trefle.fetch_species(trefle_id)
    except TrefleNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except TrefleError as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@router.post("/import", response_model=SpeciesDetail, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(current_active_user)])
def import_species(payload: TrefleImportRequest, db: Session = Depends(get_db)):
    existing = db.scalar(
        select(PlantSpecies.id).where(PlantSpecies.trefle_id == payload.trefle_id)
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="This species is already in your library.")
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
             dependencies=[Depends(current_active_user)])
def create_species(payload: SpeciesCreate, db: Session = Depends(get_db)):
    return _create_species(db, payload)


@router.get("/{species_id}", response_model=SpeciesDetail, dependencies=[Depends(current_active_user)])
def get_species(species_id: uuid.UUID, db: Session = Depends(get_db)):
    return _load_detail(db, species_id)


@router.patch("/{species_id}", response_model=SpeciesDetail, dependencies=[Depends(current_active_user)])
def update_species(species_id: uuid.UUID, payload: SpeciesUpdate, db: Session = Depends(get_db)):
    species = db.get(PlantSpecies, species_id)
    if species is None:
        raise HTTPException(status_code=404, detail="Species not found")

    data = payload.model_dump(exclude_unset=True)
    for field in ("common_name", "latin_name", "family", "category", "notes", "image_url"):
        if field in data:
            setattr(species, field, data[field])

    if data.get("tag_ids") is not None:
        species.tags = list(
            db.scalars(select(PlantTag).where(PlantTag.id.in_(data["tag_ids"]))).all()
        )

    # Only the care fields actually sent are touched (others — e.g. Trefle's
    # fertilizing/care notes — are preserved).
    cp_data = data.get("care_profile")
    if cp_data:
        cp = species.care_profile
        if cp is None:
            cp = PlantCareProfile(plant_species_id=species.id)
            db.add(cp)
            species.care_profile = cp
        for key, value in cp_data.items():
            setattr(cp, key, value)

    db.commit()
    return _load_detail(db, species.id)


@router.delete("/{species_id}", status_code=status.HTTP_204_NO_CONTENT,
               dependencies=[Depends(current_active_user)])
def delete_species(species_id: uuid.UUID, db: Session = Depends(get_db)):
    species = db.get(PlantSpecies, species_id)
    if species is None:
        raise HTTPException(status_code=404, detail="Species not found")
    in_use = db.scalar(
        select(func.count()).select_from(PlantInstance).where(PlantInstance.plant_species_id == species_id)
    )
    if in_use:
        raise HTTPException(
            status_code=409,
            detail=f"{in_use} plant(s) use this species — remove them first.",
        )
    # The ORM would NULL the care-profile FK rather than use the DB's ON DELETE
    # CASCADE, so remove it explicitly. Tag links go via the secondary table.
    if species.care_profile is not None:
        db.delete(species.care_profile)
    db.delete(species)
    db.commit()
