"""App-level invitations.

Registration is invite-only, so an invite is how a new account comes into being. An app
admin invites someone by email + app role; they accept the emailed link and set up their
account. Garden access is granted separately (assign the user to a garden — see gardens.py).
"""

import datetime
import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi_users.password import PasswordHelper
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth.deps import require_app_admin
from app.core.config import settings
from app.core.email import EmailError, send_or_raise
from app.db.session import get_db
from app.models.user import User

router = APIRouter(tags=["invites"])

INVITE_TTL_DAYS = 7
_pwd = PasswordHelper()


class InviteCreate(BaseModel):
    email: str
    role: str  # 'admin' | 'user'


class InviteOut(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    status: str
    created_at: datetime.datetime


class InviteInfo(BaseModel):
    email: str
    role: str


class InviteAccept(BaseModel):
    display_name: str
    password: str


# --- admin-managed (app level) ------------------------------------------------

@router.post("/invites", response_model=InviteOut, status_code=status.HTTP_201_CREATED)
def create_invite(payload: InviteCreate, user: User = Depends(require_app_admin), db: Session = Depends(get_db)):
    if payload.role not in ("admin", "user"):
        raise HTTPException(status_code=400, detail="Role must be 'admin' or 'user'.")
    email = payload.email.strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="Email is required.")
    if db.execute(text("SELECT 1 FROM app_user WHERE lower(email) = :e"), {"e": email}).first():
        raise HTTPException(status_code=409, detail="An account with that email already exists.")
    # An expired invite must not block a new one.
    db.execute(text("UPDATE invite SET status = 'expired' "
                    "WHERE lower(email) = :e AND status = 'pending' AND expires_at < now()"), {"e": email})
    if db.execute(text("SELECT 1 FROM invite WHERE lower(email) = :e AND status = 'pending'"),
                  {"e": email}).first():
        raise HTTPException(status_code=409, detail="An invite is already pending for that email.")

    token = secrets.token_urlsafe(32)
    expires = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=INVITE_TTL_DAYS)

    # Send the email FIRST — an invite the recipient never gets is useless, so if mail can't
    # go out we don't create a dangling pending invite; the admin sees the real SMTP error.
    link = f"{settings.app_base_url}/invite/{token}"
    try:
        send_or_raise(
            email,
            "You've been invited to WaterThing",
            f"{user.display_name} invited you to WaterThing.\n\n"
            f"Accept your invite and set up your account:\n{link}\n\n"
            f"This link expires in {INVITE_TTL_DAYS} days.",
        )
    except EmailError as exc:
        raise HTTPException(status_code=502, detail=f"Couldn't email the invite — {exc}")

    row = db.execute(
        text(
            "INSERT INTO invite (email, role, token, status, invited_by, expires_at) "
            "VALUES (:e, :r, :t, 'pending', :by, :exp) "
            "RETURNING id, email, role, status, created_at"
        ),
        {"e": email, "r": payload.role, "t": token, "by": user.id, "exp": expires},
    ).mappings().first()
    db.commit()
    return InviteOut(**row)


@router.get("/invites", response_model=list[InviteOut])
def list_invites(user: User = Depends(require_app_admin), db: Session = Depends(get_db)):
    rows = db.execute(
        text("SELECT id, email, role, status, created_at FROM invite "
             "WHERE status = 'pending' ORDER BY created_at DESC")
    ).mappings().all()
    return [InviteOut(**r) for r in rows]


@router.delete("/invites/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_invite(invite_id: uuid.UUID, user: User = Depends(require_app_admin), db: Session = Depends(get_db)):
    db.execute(
        text("UPDATE invite SET status = 'revoked' WHERE id = :i AND status = 'pending'"),
        {"i": invite_id},
    )
    db.commit()


# --- public accept flow (no auth) ---------------------------------------------

def _load_pending(db: Session, token: str):
    row = db.execute(
        text("SELECT id, email, role, expires_at FROM invite WHERE token = :t AND status = 'pending'"),
        {"t": token},
    ).mappings().first()
    if not row:
        raise HTTPException(status_code=404, detail="Invite not found or already used.")
    if row["expires_at"] and row["expires_at"] < datetime.datetime.now(datetime.timezone.utc):
        raise HTTPException(status_code=410, detail="This invite has expired.")
    return row


@router.get("/invites/{token}", response_model=InviteInfo)
def get_invite(token: str, db: Session = Depends(get_db)):
    row = _load_pending(db, token)
    return InviteInfo(email=row["email"], role=row["role"])


@router.post("/invites/{token}/accept", status_code=status.HTTP_204_NO_CONTENT)
def accept_invite(token: str, payload: InviteAccept, db: Session = Depends(get_db)):
    row = _load_pending(db, token)
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    email = row["email"].strip().lower()

    if db.execute(text("SELECT 1 FROM app_user WHERE lower(email) = :e"), {"e": email}).first():
        # an account appeared since the invite went out — don't silently overwrite it
        raise HTTPException(status_code=409, detail="An account with that email already exists.")
    user_id = db.execute(
        text(
            "INSERT INTO app_user (display_name, email, password_hash, role) "
            "VALUES (:n, :e, :p, :r) RETURNING id"
        ),
        {"n": payload.display_name.strip() or email, "e": email,
         "p": _pwd.hash(payload.password), "r": row["role"]},
    ).scalar()
    db.execute(
        text("UPDATE invite SET status = 'accepted', accepted_user_id = :u, accepted_at = now() WHERE id = :i"),
        {"u": user_id, "i": row["id"]},
    )
    db.commit()
