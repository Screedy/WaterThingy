import uuid

from fastapi import APIRouter, Depends, HTTPException, status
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


class MemberOut(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str | None = None
    role: str | None = None


class MemberAdd(BaseModel):
    email: str


def _require_member(db: Session, garden_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """The caller must be a member of the garden to see/manage it (404 otherwise)."""
    ok = db.execute(
        text("SELECT 1 FROM garden_member WHERE garden_id = :g AND user_id = :u"),
        {"g": garden_id, "u": user_id},
    ).first()
    if not ok:
        raise HTTPException(status_code=404, detail="Garden not found")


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


@router.delete("/{garden_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_garden(garden_id: uuid.UUID, user: User = Depends(require_writer), db: Session = Depends(get_db)):
    _require_member(db, garden_id, user.id)
    mine = db.execute(
        text("SELECT count(*) FROM garden_member WHERE user_id = :u"), {"u": user.id}
    ).scalar()
    if mine <= 1:
        raise HTTPException(status_code=400, detail="You can't delete your only garden.")
    db.execute(text("DELETE FROM garden WHERE id = :g"), {"g": garden_id})  # cascades its data
    db.commit()


@router.get("/{garden_id}/members", response_model=list[MemberOut])
def list_members(garden_id: uuid.UUID, user: User = Depends(current_active_user), db: Session = Depends(get_db)):
    _require_member(db, garden_id, user.id)
    rows = db.execute(
        text(
            "SELECT m.user_id, u.email, u.display_name, m.role "
            "FROM garden_member m JOIN app_user u ON u.id = m.user_id "
            "WHERE m.garden_id = :g ORDER BY m.created_at"
        ),
        {"g": garden_id},
    ).mappings().all()
    return [MemberOut(**r) for r in rows]


@router.post("/{garden_id}/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def add_member(garden_id: uuid.UUID, payload: MemberAdd, user: User = Depends(require_writer), db: Session = Depends(get_db)):
    _require_member(db, garden_id, user.id)
    target = db.execute(
        text("SELECT id, email, display_name FROM app_user WHERE lower(email) = lower(:e)"),
        {"e": payload.email.strip()},
    ).mappings().first()
    if not target:
        raise HTTPException(status_code=404, detail="No user with that email.")
    if db.execute(text("SELECT 1 FROM garden_member WHERE garden_id = :g AND user_id = :u"),
                  {"g": garden_id, "u": target["id"]}).first():
        raise HTTPException(status_code=409, detail="Already a member.")
    db.execute(
        text("INSERT INTO garden_member (garden_id, user_id, role) VALUES (:g, :u, 'member')"),
        {"g": garden_id, "u": target["id"]},
    )
    db.commit()
    return MemberOut(user_id=target["id"], email=target["email"], display_name=target["display_name"], role="member")


@router.delete("/{garden_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(garden_id: uuid.UUID, member_id: uuid.UUID, user: User = Depends(require_writer), db: Session = Depends(get_db)):
    _require_member(db, garden_id, user.id)
    count = db.execute(
        text("SELECT count(*) FROM garden_member WHERE garden_id = :g"), {"g": garden_id}
    ).scalar()
    if count <= 1:
        raise HTTPException(status_code=400, detail="A garden needs at least one member.")
    db.execute(
        text("DELETE FROM garden_member WHERE garden_id = :g AND user_id = :u"),
        {"g": garden_id, "u": member_id},
    )
    db.commit()
