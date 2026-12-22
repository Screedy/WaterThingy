import datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth.deps import current_active_user, garden_role
from app.db.session import get_db
from app.models.user import User
from app.routers._garden import require_timezone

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
    my_role: str = "viewer"  # the caller's own per-garden role — drives frontend write-gating


class MemberOut(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str | None = None
    role: str | None = None
    created_at: datetime.datetime | None = None  # when they joined the garden


class MemberRoleUpdate(BaseModel):
    role: str  # 'editor' | 'viewer' | 'owner' (= transfer ownership)


class MemberAdd(BaseModel):
    email: str
    role: str = "viewer"  # 'editor' | 'viewer'


def _require_member(db: Session, garden_id: uuid.UUID, user_id: uuid.UUID) -> None:
    """The caller must be a member of the garden to see it (404 otherwise — don't leak existence)."""
    if garden_role(db, garden_id, user_id) is None:
        raise HTTPException(status_code=404, detail="Garden not found")


def _require_owner(db: Session, garden_id: uuid.UUID, user: User) -> None:
    """Manage a garden's members/invites/lifecycle: its owner, or an app admin."""
    if user.role == "admin" or garden_role(db, garden_id, user.id) == "owner":
        return
    # 404 (not 403) when not even a member, so we don't reveal the garden exists.
    if garden_role(db, garden_id, user.id) is None:
        raise HTTPException(status_code=404, detail="Garden not found")
    raise HTTPException(status_code=403, detail="Only the garden owner can do this.")


@router.get("", response_model=list[GardenOut])
def list_gardens(user: User = Depends(current_active_user), db: Session = Depends(get_db)):
    rows = db.execute(
        text(
            "SELECT g.id, g.name, g.garden_type, g.timezone, g.weather_location, m.role AS my_role "
            "FROM garden g JOIN garden_member m ON m.garden_id = g.id "
            "WHERE m.user_id = :uid ORDER BY g.created_at, g.id"
        ),
        {"uid": user.id},
    ).mappings().all()
    return [GardenOut(**r) for r in rows]


@router.post("", response_model=GardenOut, status_code=status.HTTP_201_CREATED)
def create_garden(payload: GardenCreate, user: User = Depends(current_active_user), db: Session = Depends(get_db)):
    require_timezone(db, payload.timezone)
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
    return GardenOut(**row, my_role="owner")


@router.delete("/{garden_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_garden(garden_id: uuid.UUID, user: User = Depends(current_active_user), db: Session = Depends(get_db)):
    _require_owner(db, garden_id, user)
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
            "SELECT m.user_id, u.email, u.display_name, m.role, m.created_at "
            "FROM garden_member m JOIN app_user u ON u.id = m.user_id "
            "WHERE m.garden_id = :g ORDER BY m.created_at"
        ),
        {"g": garden_id},
    ).mappings().all()
    return [MemberOut(**r) for r in rows]


@router.post("/{garden_id}/members", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def add_member(garden_id: uuid.UUID, payload: MemberAdd,
               user: User = Depends(current_active_user), db: Session = Depends(get_db)):
    """Assign an *existing* app user to this garden (owner only). New people are invited to
    the app first (Users management); this just grants an account access to the garden."""
    _require_owner(db, garden_id, user)
    if payload.role not in ("editor", "viewer"):
        raise HTTPException(status_code=400, detail="Role must be 'editor' or 'viewer'.")
    target = db.execute(
        text("SELECT id, email, display_name FROM app_user WHERE lower(email) = lower(:e)"),
        {"e": payload.email.strip()},
    ).mappings().first()
    if not target:
        raise HTTPException(status_code=404, detail="No account with that email — invite them to the app first.")
    if garden_role(db, garden_id, target["id"]) is not None:
        raise HTTPException(status_code=409, detail="Already a member.")
    row = db.execute(
        text(
            "INSERT INTO garden_member (garden_id, user_id, role) VALUES (:g, :u, :r) "
            "RETURNING created_at"
        ),
        {"g": garden_id, "u": target["id"], "r": payload.role},
    ).mappings().first()
    db.commit()
    return MemberOut(user_id=target["id"], email=target["email"], display_name=target["display_name"],
                     role=payload.role, created_at=row["created_at"])


@router.patch("/{garden_id}/members/{member_id}", response_model=MemberOut)
def set_member_role(garden_id: uuid.UUID, member_id: uuid.UUID, payload: MemberRoleUpdate,
                    user: User = Depends(current_active_user), db: Session = Depends(get_db)):
    """Change a member's per-garden role (owner only). Assigning 'owner' transfers the
    garden: the previous owner becomes an editor, so there is always exactly one."""
    _require_owner(db, garden_id, user)
    if payload.role not in ("owner", "editor", "viewer"):
        raise HTTPException(status_code=400, detail="Role must be 'owner', 'editor' or 'viewer'.")
    if garden_role(db, garden_id, member_id) == "owner":
        raise HTTPException(status_code=400, detail="Can't change the owner's role.")
    row = db.execute(
        text(
            "UPDATE garden_member SET role = :r WHERE garden_id = :g AND user_id = :u "
            "RETURNING user_id"
        ),
        {"r": payload.role, "g": garden_id, "u": member_id},
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="Member not found.")
    if payload.role == "owner":
        db.execute(
            text("UPDATE garden_member SET role = 'editor' "
                 "WHERE garden_id = :g AND user_id <> :u AND role = 'owner'"),
            {"g": garden_id, "u": member_id},
        )
    db.commit()
    target = db.execute(
        text("SELECT id AS user_id, email, display_name FROM app_user WHERE id = :u"),
        {"u": member_id},
    ).mappings().first()
    return MemberOut(role=payload.role, **target)


@router.delete("/{garden_id}/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(garden_id: uuid.UUID, member_id: uuid.UUID, user: User = Depends(current_active_user), db: Session = Depends(get_db)):
    _require_owner(db, garden_id, user)
    if garden_role(db, garden_id, member_id) == "owner":
        raise HTTPException(status_code=400, detail="Can't remove the garden owner.")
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
