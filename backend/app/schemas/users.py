import uuid

from fastapi_users import schemas


class UserRead(schemas.BaseUser[uuid.UUID]):
    """Public user representation. Never includes the password hash.

    ``email`` is widened from ``EmailStr`` to ``str``: this is an *output*
    schema, so it should faithfully serialize whatever is already stored,
    even a reserved-TLD address (``EmailStr`` rejects e.g. ``.local``/``.test``)
    that predates stricter validation. Input validation still happens on
    ``UserCreate``.
    """

    email: str
    display_name: str
    role: str


class UserCreate(schemas.BaseUserCreate):
    display_name: str


class UserUpdate(schemas.BaseUserUpdate):
    display_name: str | None = None
