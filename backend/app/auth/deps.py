import uuid

from fastapi import Depends, HTTPException, status
from fastapi_users import FastAPIUsers

from app.auth.backend import auth_backend
from app.auth.users import get_user_manager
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
