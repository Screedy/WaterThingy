from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError

from app.auth.deps import fastapi_users
from app.auth.router import router as auth_router
from app.routers import (
    containers,
    gardens,
    instance,
    invites,
    plants,
    settings,
    setup,
    soil_mixes,
    species,
    users_admin,
)
from app.schemas.users import UserRead, UserUpdate

app = FastAPI()


@app.exception_handler(IntegrityError)
@app.exception_handler(DataError)
def rejected_by_database(request: Request, exc: IntegrityError | DataError) -> JSONResponse:
    """Input that breaks a DB constraint is the caller's error, not a 500."""
    if getattr(exc.orig, "sqlstate", None) == "23505":  # unique_violation
        return JSONResponse(status_code=409, content={"detail": "That already exists."})
    return JSONResponse(status_code=422, content={"detail": "A value is missing or not allowed."})


# --- Auth (cookie-JWT) ---
# Custom login (with "remember me") + logout + self-delete. POST /api/auth/login, /logout
app.include_router(auth_router, prefix="/api", tags=["auth"])
# No public register router: registration is invite-only (see routers/invites.py accept flow).
# POST /api/auth/forgot-password, POST /api/auth/reset-password
app.include_router(
    fastapi_users.get_reset_password_router(), prefix="/api/auth", tags=["auth"]
)
# GET /api/users/me, PATCH /api/users/me, admin user management
app.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/api/users",
    tags=["users"],
)

# --- Public (pre-auth) ---
app.include_router(instance.router, prefix="/api")
# First admin on a new install; refuses once any account exists.
app.include_router(setup.router, prefix="/api")

# --- Settings ---
app.include_router(settings.router, prefix="/api")

# --- Domain ---
app.include_router(plants.router, prefix="/api")
app.include_router(species.router, prefix="/api")
app.include_router(containers.router, prefix="/api")
app.include_router(soil_mixes.router, prefix="/api")
app.include_router(gardens.router, prefix="/api")
app.include_router(invites.router, prefix="/api")
app.include_router(users_admin.router, prefix="/api")


@app.get("/api/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
