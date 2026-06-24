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

# Roles allowed to mutate domain data (the app's own RBAC; viewer is read-only).
WRITER_ROLES = ("admin", "editor")


def require_writer(user: User = Depends(current_active_user)) -> User:
    """Require an authenticated user whose role may create/modify data."""
    if user.role not in WRITER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This action requires the admin or editor role.",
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
                "WHERE m.user_id = :uid ORDER BY g.created_at"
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
