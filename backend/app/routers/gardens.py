import uuid

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth.deps import current_active_user, require_writer
from app.db.session import get_db
from app.models.user import User

router = APIRouter(prefix="/gardens", tags=["gardens"])


class GardenCreate(BaseModel):
    name: str
    garden_type: str | None = None
    description: str | None = None  # free-text location note ("South-facing · 3rd floor")
    timezone: str | None = None
    weather_location: str | None = None


class GardenOut(BaseModel):
    id: uuid.UUID
    name: str
    garden_type: str | None = None
    timezone: str | None = None
    weather_location: str | None = None


@router.get("", response_model=list[GardenOut])
def list_gardens(user: User = Depends(current_active_user), db: Session = Depends(get_db)):
    rows = db.execute(
        text(
            "SELECT g.id, g.name, g.garden_type, g.timezone, g.weather_location "
            "FROM garden g JOIN garden_member m ON m.garden_id = g.id "
            "WHERE m.user_id = :uid ORDER BY g.created_at"
        ),
        {"uid": user.id},
    ).mappings().all()
    return [GardenOut(**r) for r in rows]


@router.post("", response_model=GardenOut, status_code=status.HTTP_201_CREATED)
def create_garden(payload: GardenCreate, user: User = Depends(require_writer), db: Session = Depends(get_db)):
    row = db.execute(
        text(
            "INSERT INTO garden (name, garden_type, description, timezone, weather_location) "
            "VALUES (:name, :gt, :descr, COALESCE(:tz, 'UTC'), :wl) "
            "RETURNING id, name, garden_type, timezone, weather_location"
        ),
        {
            "name": payload.name,
            "gt": payload.garden_type,
            "descr": payload.description,
            "tz": payload.timezone,
            "wl": payload.weather_location,
        },
    ).mappings().first()
    # the creator becomes a member (owner) of the new garden
    db.execute(
        text("INSERT INTO garden_member (garden_id, user_id, role) VALUES (:gid, :uid, 'owner')"),
        {"gid": row["id"], "uid": user.id},
    )
    db.commit()
    return GardenOut(**row)
