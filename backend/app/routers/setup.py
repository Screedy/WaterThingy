"""First-run setup: creates the first admin on a new install.

Public by necessity, so it only works while there are no accounts at all.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi_users.password import PasswordHelper
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_db

router = APIRouter(prefix="/setup", tags=["setup"])


class SetupCreate(BaseModel):
    display_name: str = Field(max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=1024)
    server_name: str = Field(default="", max_length=200)


def setup_needed(db: Session) -> bool:
    return not db.scalar(text("SELECT EXISTS (SELECT 1 FROM app_user)"))


@router.post("", status_code=status.HTTP_204_NO_CONTENT)
def create_first_admin(payload: SetupCreate, db: Session = Depends(get_db)):
    # The lock makes two simultaneous requests take turns, so only one can win.
    db.execute(text("LOCK TABLE app_user IN SHARE ROW EXCLUSIVE MODE"))
    if not setup_needed(db):
        raise HTTPException(status_code=409, detail="This server is already set up.")
    email = payload.email.lower()
    db.execute(
        text("INSERT INTO app_user (display_name, email, password_hash, role) VALUES (:n, :e, :p, 'admin')"),
        {"n": payload.display_name.strip() or email, "e": email, "p": PasswordHelper().hash(payload.password)},
    )
    if name := payload.server_name.strip():
        db.execute(
            text("INSERT INTO instance_setting (id, server_name) VALUES (true, :s) "
                 "ON CONFLICT (id) DO UPDATE SET server_name = EXCLUDED.server_name"),
            {"s": name},
        )
    db.commit()
