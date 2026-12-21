"""App-level user administration (app admins only).

Separate from fastapi-users' built-in /users routes (which are superuser-gated, and our
admin isn't a superuser). Mounted at /api/admin/users to avoid colliding with /users/me.
"""

import datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth.deps import require_app_admin
from app.core.email import smtp_test
from app.db.session import get_db
from app.models.user import User
from app.routers._garden import gardens_left_ownerless_by, prune_orphaned_gardens

router = APIRouter(prefix="/admin", tags=["users-admin"])


class SmtpTest(BaseModel):
    email: str | None = None  # defaults to the requesting admin's own address


class SmtpTestResult(BaseModel):
    ok: bool
    detail: str


@router.post("/smtp-test", response_model=SmtpTestResult)
def test_smtp(payload: SmtpTest, user: User = Depends(require_app_admin)):
    """Send a test email (to the given address, or the admin's own) and report the result —
    including the real SMTP error, so misconfiguration is diagnosable from the UI."""
    ok, detail = smtp_test((payload.email or user.email).strip())
    return SmtpTestResult(ok=ok, detail=detail)


class AppUserOut(BaseModel):
    id: uuid.UUID
    email: str
    display_name: str
    role: str
    last_login_at: datetime.datetime | None = None


class RoleUpdate(BaseModel):
    role: str  # 'admin' | 'user'


def admin_count(db: Session) -> int:
    return db.execute(text("SELECT count(*) FROM app_user WHERE role = 'admin'")).scalar()


@router.get("/users", response_model=list[AppUserOut])
def list_users(user: User = Depends(require_app_admin), db: Session = Depends(get_db)):
    rows = db.execute(
        text("SELECT id, email, display_name, role, last_login_at FROM app_user ORDER BY created_at")
    ).mappings().all()
    return [AppUserOut(**r) for r in rows]


@router.patch("/users/{user_id}/role", response_model=AppUserOut)
def set_role(user_id: uuid.UUID, payload: RoleUpdate,
             user: User = Depends(require_app_admin), db: Session = Depends(get_db)):
    if payload.role not in ("admin", "user"):
        raise HTTPException(status_code=400, detail="Role must be 'admin' or 'user'.")
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="You can't change your own role.")
    target = db.execute(
        text("SELECT id, role FROM app_user WHERE id = :u"), {"u": user_id}
    ).mappings().first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target["role"] == "admin" and payload.role != "admin" and admin_count(db) <= 1:
        raise HTTPException(status_code=400, detail="There must be at least one admin.")
    row = db.execute(
        text("UPDATE app_user SET role = :r WHERE id = :u "
             "RETURNING id, email, display_name, role, last_login_at"),
        {"r": payload.role, "u": user_id},
    ).mappings().first()
    db.commit()
    return AppUserOut(**row)


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: uuid.UUID, user: User = Depends(require_app_admin), db: Session = Depends(get_db)):
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="Use Danger zone to delete your own account.")
    target = db.execute(
        text("SELECT role FROM app_user WHERE id = :u"), {"u": user_id}
    ).mappings().first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target["role"] == "admin" and admin_count(db) <= 1:
        raise HTTPException(status_code=400, detail="There must be at least one admin.")
    # Gardens others still use must keep an owner: the admin doing the removal takes over.
    for g in gardens_left_ownerless_by(db, user_id):
        db.execute(
            text("INSERT INTO garden_member (garden_id, user_id, role) VALUES (:g, :u, 'owner') "
                 "ON CONFLICT (garden_id, user_id) DO UPDATE SET role = 'owner'"),
            {"g": g.id, "u": user.id},
        )
    # FK cascade removes their garden memberships; prune any garden that leaves empty.
    db.execute(text("DELETE FROM app_user WHERE id = :u"), {"u": user_id})
    prune_orphaned_gardens(db)
    db.commit()
