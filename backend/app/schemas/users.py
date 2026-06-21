import uuid

from fastapi_users import schemas


class UserRead(schemas.BaseUser[uuid.UUID]):
    """Public user representation. Never includes the password hash.

    ``email`` is widened from ``EmailStr`` to ``str``: this is an *output*
    schema, so it should faithfully serialize whatever is already stored
    (e.g. the seeded ``admin@waterthingy.local``, whose reserved ``.local``
    TLD ``EmailStr`` would reject). Input validation still happens on
    ``UserCreate``.
    """

    email: str
    display_name: str
    role: str


class UserCreate(schemas.BaseUserCreate):
    display_name: str


class UserUpdate(schemas.BaseUserUpdate):
    display_name: str | None = None
