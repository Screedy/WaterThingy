import asyncio
import datetime
import logging
import uuid
from collections.abc import AsyncGenerator
from typing import Optional

from fastapi import Depends, Request, Response
from fastapi_users import BaseUserManager, UUIDIDMixin
from fastapi_users.db import SQLAlchemyUserDatabase
from fastapi_users.exceptions import InvalidPasswordException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.email import EmailError, send_or_raise
from app.db.session import get_async_session
from app.models.user import User
from app.schemas.users import UserCreate

logger = logging.getLogger(__name__)


async def get_user_db(
    session: AsyncSession = Depends(get_async_session),
) -> AsyncGenerator[SQLAlchemyUserDatabase, None]:
    yield SQLAlchemyUserDatabase(session, User)


def _send_reset_email(to: str, link: str) -> None:
    """Failures are logged, not raised: /forgot-password answers 202 whatever happens here."""
    try:
        send_or_raise(
            to,
            "Reset your WaterThing password",
            f"Reset your password:\n{link}\n\n"
            f"If you didn't request this, you can ignore this email.",
        )
    except EmailError as exc:
        logger.warning("Password reset email to %s failed: %s", to, exc)


class UserManager(UUIDIDMixin, BaseUserManager[User, uuid.UUID]):
    """Hooks for password rules and login bookkeeping.

    Token secrets are sourced from settings, never hardcoded. Password hashing
    is handled by fastapi-users' default helper (argon2 via pwdlib).
    """

    reset_password_token_secret = settings.jwt_secret
    verification_token_secret = settings.jwt_secret

    async def validate_password(
        self, password: str, user: UserCreate | User
    ) -> None:
        if len(password) < 8:
            raise InvalidPasswordException("Password must be at least 8 characters long.")
        if user.email and user.email.lower() in password.lower():
            raise InvalidPasswordException("Password must not contain your email.")

    async def on_after_login(
        self,
        user: User,
        request: Optional[Request] = None,
        response: Optional[Response] = None,
    ) -> None:
        user.last_login_at = datetime.datetime.now(datetime.timezone.utc)
        await self.user_db.update(user, {"last_login_at": user.last_login_at})

    async def on_after_forgot_password(
        self, user: User, token: str, request: Optional[Request] = None
    ) -> None:
        """Email the reset link from a worker thread, without waiting for it: SMTP blocks for
        up to 15 s, which would stall every async route (sign-in included), and the delay
        would reveal that the account exists.
        """
        link = f"{settings.app_base_url}/reset-password?token={token}"
        asyncio.get_running_loop().run_in_executor(None, _send_reset_email, user.email, link)


async def get_user_manager(
    user_db: SQLAlchemyUserDatabase = Depends(get_user_db),
) -> AsyncGenerator[UserManager, None]:
    yield UserManager(user_db)
