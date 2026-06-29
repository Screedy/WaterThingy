import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.auth.deps import current_active_user, current_garden_id, require_garden_owner
from app.db.session import get_db
from app.models.instance import InstanceSetting
from app.schemas.settings import GeneralSettings, GeneralSettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])


def _read_general(db: Session, garden_id: uuid.UUID) -> GeneralSettings:
    setting = db.scalar(select(InstanceSetting).limit(1))
    garden = db.execute(
        text("SELECT name, timezone, weather_location FROM garden WHERE id = :id"),
        {"id": garden_id},
    ).first()
    return GeneralSettings(
        server_name=setting.server_name if setting else "home-server-01",
        garden_name=garden.name if garden else None,
        timezone=garden.timezone if garden else None,
        weather_location=garden.weather_location if garden else None,
    )


@router.get("/general", response_model=GeneralSettings, dependencies=[Depends(current_active_user)])
def get_general(garden: uuid.UUID = Depends(current_garden_id), db: Session = Depends(get_db)):
    return _read_general(db, garden)


@router.patch("/general", response_model=GeneralSettings)
def update_general(payload: GeneralSettingsUpdate, garden: uuid.UUID = Depends(require_garden_owner), db: Session = Depends(get_db)):
    # ponytail: garden owner edits garden name/tz/weather here; server_name is instance-global
    # but stays in this one form, so an owner can change it too. Split out to require_app_admin
    # if/when instance settings get their own admin-only screen.
    data = payload.model_dump(exclude_unset=True)

    if data.get("server_name"):  # instance-global
        setting = db.scalar(select(InstanceSetting).limit(1))
        if setting is None:
            db.add(InstanceSetting(server_name=data["server_name"]))
        else:
            setting.server_name = data["server_name"]

    # name / timezone / weather belong to the active garden.
    if data.get("garden_name"):
        db.execute(text("UPDATE garden SET name = :n WHERE id = :id"), {"n": data["garden_name"], "id": garden})
    if data.get("timezone"):
        db.execute(text("UPDATE garden SET timezone = :tz WHERE id = :id"), {"tz": data["timezone"], "id": garden})
    if "weather_location" in data:
        db.execute(text("UPDATE garden SET weather_location = :wl WHERE id = :id"),
                   {"wl": data["weather_location"] or None, "id": garden})

    db.commit()
    return _read_general(db, garden)
