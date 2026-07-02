from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users.authentication import CookieTransport, JWTStrategy
from fastapi_users.router.common import ErrorCode
from sqlalchemy.orm import Session

from app.auth.backend import cookie_transport
from app.auth.deps import current_active_user
from app.auth.users import UserManager, get_user_manager
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.routers._garden import prune_orphaned_gardens

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(
    request: Request,
    credentials: OAuth2PasswordRequestForm = Depends(),
    remember: bool = Form(False),
    user_manager: UserManager = Depends(get_user_manager),
):
    """Cookie-JWT login with optional "remember me".

    Mirrors fastapi-users' stock login route, but chooses the token + cookie
    lifetime per request so a checked "remember me" yields a long-lived
    persistent session instead of the default short one.
    """
    user = await user_manager.authenticate(credentials)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=ErrorCode.LOGIN_BAD_CREDENTIALS,
        )

    lifetime = (
        settings.remember_token_lifetime_seconds
        if remember
        else settings.access_token_lifetime_seconds
    )
    strategy = JWTStrategy(secret=settings.jwt_secret, lifetime_seconds=lifetime)
    token = await strategy.write_token(user)

    transport = CookieTransport(
        cookie_name=settings.auth_cookie_name,
        cookie_max_age=lifetime,
        cookie_secure=settings.auth_cookie_secure,
        cookie_httponly=True,
        cookie_samesite="lax",
    )
    response = await transport.get_login_response(token)
    await user_manager.on_after_login(user, request, response)
    return response


@router.post("/logout")
async def logout(user: User = Depends(current_active_user)):
    """Clear the auth cookie. JWT is stateless, so this just expires the cookie."""
    return await cookie_transport.get_logout_response()


@router.delete("/account")
async def delete_account(
    user: User = Depends(current_active_user),
    user_manager: UserManager = Depends(get_user_manager),
    db: Session = Depends(get_db),
):
    """Self-delete the current account, then clear the cookie.

    Every FK into app_user is ON DELETE CASCADE / SET NULL, so this also removes the
    user's garden memberships; user_manager.delete() commits that on its own (separate
    async session), so any garden left with zero members can then be pruned via a normal
    sync session.
    """
    await user_manager.delete(user)
    prune_orphaned_gardens(db)
    db.commit()
    return await cookie_transport.get_logout_response()
