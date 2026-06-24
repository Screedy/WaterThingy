from fastapi import FastAPI

from app.auth.deps import fastapi_users
from app.auth.router import router as auth_router
from app.routers import containers, gardens, instance, plants, settings, soil_mixes, species
from app.schemas.users import UserCreate, UserRead, UserUpdate

app = FastAPI()

# --- Auth (cookie-JWT) ---
# Custom login (with "remember me") + logout. POST /api/auth/login, /logout
app.include_router(auth_router, prefix="/api", tags=["auth"])
# POST /api/auth/register
app.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/api/auth",
    tags=["auth"],
)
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

# --- Settings ---
app.include_router(settings.router, prefix="/api")

# --- Domain ---
app.include_router(plants.router, prefix="/api")
app.include_router(species.router, prefix="/api")
app.include_router(containers.router, prefix="/api")
app.include_router(soil_mixes.router, prefix="/api")
app.include_router(gardens.router, prefix="/api")


@app.get("/api/health", tags=["Health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
