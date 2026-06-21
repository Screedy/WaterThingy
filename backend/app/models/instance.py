import datetime

from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class InstanceSetting(Base):
    """Single-row table holding instance-wide settings (e.g. the server name)."""

    __tablename__ = "instance_setting"

    id: Mapped[bool] = mapped_column(primary_key=True, default=True)
    server_name: Mapped[str]
    created_at: Mapped[datetime.datetime | None]
    updated_at: Mapped[datetime.datetime | None]
