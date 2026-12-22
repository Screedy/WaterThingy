import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi_users import FastAPIUsers
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.auth.backend import auth_backend
from app.auth.users import get_user_manager
from app.db.session import get_db
from app.models.user import User

fastapi_users = FastAPIUsers[User, uuid.UUID](get_user_manager, [auth_backend])

# Dependencies for route protection.
current_active_user = fastapi_users.current_user(active=True)
current_superuser = fastapi_users.current_user(active=True, superuser=True)

def require_app_admin(user: User = Depends(current_active_user)) -> User:
    """Require an app-level administrator (manages users; can manage any garden)."""
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This action requires an app administrator.",
        )
    return user


def current_garden_id(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_active_user),
) -> uuid.UUID:
    """The garden a request operates on — resolved ONLY among gardens the user can access.

    Reads the `X-Garden-Id` header; if it names a garden the user is a member of, uses it.
    Otherwise (missing/invalid/not-a-member) falls back to the user's own first garden, so a
    stale or forged header can never leak another user's data. 403 if the user has no gardens.
    """
    mine = list(
        db.execute(
            text(
                "SELECT g.id FROM garden g JOIN garden_member m ON m.garden_id = g.id "
                "WHERE m.user_id = :uid ORDER BY g.created_at, g.id"
            ),
            {"uid": user.id},
        ).scalars()
    )
    if not mine:
        raise HTTPException(status_code=403, detail="You don't have access to any garden.")

    header = request.headers.get("X-Garden-Id")
    if header:
        try:
            requested = uuid.UUID(header)
            if requested in mine:
                return requested
        except ValueError:
            pass
    return mine[0]


def garden_role(db: Session, garden_id: uuid.UUID, user_id: uuid.UUID) -> str | None:
    """The caller's per-garden role (owner/editor/viewer), or None if not a member."""
    return db.execute(
        text("SELECT role FROM garden_member WHERE garden_id = :g AND user_id = :u"),
        {"g": garden_id, "u": user_id},
    ).scalar()


def require_garden_writer(
    garden: uuid.UUID = Depends(current_garden_id),
    user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
) -> uuid.UUID:
    """Gate a mutation on the active garden: caller must be owner or editor there.

    Returns the garden id so a route can use it directly:
    ``garden: uuid.UUID = Depends(require_garden_writer)``.
    """
    if garden_role(db, garden, user.id) not in ("owner", "editor"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This garden is read-only for you.")
    return garden


def require_garden_owner(
    garden: uuid.UUID = Depends(current_garden_id),
    user: User = Depends(current_active_user),
    db: Session = Depends(get_db),
) -> uuid.UUID:
    """Gate garden administration (members, invites, delete, settings): owner — or an app admin."""
    if user.role == "admin" or garden_role(db, garden, user.id) == "owner":
        return garden
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the garden owner can do this.")
