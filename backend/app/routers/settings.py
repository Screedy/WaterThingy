from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.auth.deps import current_active_user, require_writer
from app.db.session import get_db
from app.models.instance import InstanceSetting
from app.schemas.settings import GeneralSettings, GeneralSettingsUpdate

router = APIRouter(prefix="/settings", tags=["settings"])


def _read_general(db: Session) -> GeneralSettings:
    setting = db.scalar(select(InstanceSetting).limit(1))
    garden = db.execute(
        text("SELECT name, timezone FROM garden ORDER BY created_at LIMIT 1")
    ).first()
    return GeneralSettings(
        server_name=setting.server_name if setting else "home-server-01",
        garden_name=garden.name if garden else None,
        timezone=garden.timezone if garden else None,
    )


@router.get("/general", response_model=GeneralSettings, dependencies=[Depends(current_active_user)])
def get_general(db: Session = Depends(get_db)):
    return _read_general(db)


@router.patch("/general", response_model=GeneralSettings, dependencies=[Depends(require_writer)])
def update_general(payload: GeneralSettingsUpdate, db: Session = Depends(get_db)):
    data = payload.model_dump(exclude_unset=True)

    if data.get("server_name"):
        setting = db.scalar(select(InstanceSetting).limit(1))
        if setting is None:
            db.add(InstanceSetting(server_name=data["server_name"]))
        else:
            setting.server_name = data["server_name"]

    # The default garden (Phase 1 has one) carries the name + timezone.
    garden_id = db.execute(text("SELECT id FROM garden ORDER BY created_at LIMIT 1")).scalar()
    if garden_id is not None:
        if data.get("garden_name"):
            db.execute(text("UPDATE garden SET name = :n WHERE id = :id"),
                       {"n": data["garden_name"], "id": garden_id})
        if data.get("timezone"):
            db.execute(text("UPDATE garden SET timezone = :tz WHERE id = :id"),
                       {"tz": data["timezone"], "id": garden_id})

    db.commit()
    return _read_general(db)
