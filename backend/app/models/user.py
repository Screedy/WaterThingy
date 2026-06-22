import datetime
import uuid

from sqlalchemy import func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class User(Base):
    """fastapi-users user, mapped onto the existing ``app_user`` table.

    fastapi-users requires the attributes ``id``, ``email``, ``hashed_password``,
    ``is_active``, ``is_superuser`` and ``is_verified``. The schema stores the
    hash in a column named ``password_hash``, so that attribute is mapped to the
    real column name. ``display_name`` and ``role`` are app-specific extras.
    """

    __tablename__ = "app_user"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(unique=True, index=True)
    # fastapi-users expects `hashed_password`; the column is `password_hash`.
    hashed_password: Mapped[str] = mapped_column("password_hash")

    display_name: Mapped[str]
    role: Mapped[str] = mapped_column(default="viewer")

    is_active: Mapped[bool] = mapped_column(default=True)
    is_superuser: Mapped[bool] = mapped_column(default=False)
    is_verified: Mapped[bool] = mapped_column(default=False)

    last_login_at: Mapped[datetime.datetime | None]
    created_at: Mapped[datetime.datetime | None] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime.datetime | None] = mapped_column(server_default=func.now())
