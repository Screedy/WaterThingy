"""Shared garden-scoped query helpers used by the domain routers.

Every domain row carries a ``garden_id``; a request may only touch rows in the active
garden (resolved by ``current_garden_id``). These two helpers centralize the "fetch a row
in this garden or 404" and "the referenced FK must live in this garden or 400" patterns
that were duplicated across containers/plants/soil_mixes.
"""

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session


def get_in_garden(db: Session, model, id_, garden, name: str, options=()):
    """Return the row with ``id_`` in ``garden``, or raise 404 ``"{name} not found"``.

    ``options`` is an optional sequence of SQLAlchemy loader options (e.g. ``selectinload``).
    """
    stmt = select(model).where(model.id == id_, model.garden_id == garden)
    if options:
        stmt = stmt.options(*options)
    obj = db.scalars(stmt).first()
    if obj is None:
        raise HTTPException(status_code=404, detail=f"{name} not found")
    return obj


def require_fk_in_garden(db: Session, model, id_, garden, name: str) -> None:
    """Validate a referenced FK: if ``id_`` is set it must point at a row in ``garden``.

    No-ops when ``id_`` is None (the FK is optional); raises 400 otherwise. ``name`` is the
    field name so the message reads e.g. ``"soil_mix_id does not exist in this garden"``.
    """
    if id_ is None:
        return
    obj = db.get(model, id_)
    if obj is None or obj.garden_id != garden:
        raise HTTPException(status_code=400, detail=f"{name} does not exist in this garden")


def require_timezone(db: Session, tz: str | None) -> None:
    """400 unless Postgres knows ``tz`` — it is what evaluates `AT TIME ZONE` with it."""
    if tz and not db.execute(text("SELECT 1 FROM pg_timezone_names WHERE name = :tz"), {"tz": tz}).first():
        raise HTTPException(status_code=400, detail="Unknown time zone.")


def gardens_left_ownerless_by(db: Session, user_id):
    """Gardens (id, name) that other people use but only ``user_id`` owns."""
    return db.execute(text(
        "SELECT g.id, g.name FROM garden g JOIN garden_member m ON m.garden_id = g.id "
        "WHERE m.user_id = :u AND m.role = 'owner' "
        "AND EXISTS (SELECT 1 FROM garden_member o WHERE o.garden_id = g.id AND o.user_id <> :u) "
        "AND NOT EXISTS (SELECT 1 FROM garden_member o WHERE o.garden_id = g.id "
        "                AND o.user_id <> :u AND o.role = 'owner') "
        "ORDER BY g.name"
    ), {"u": user_id}).all()


def prune_orphaned_gardens(db: Session) -> None:
    """Delete any garden left with zero members. Call right after deleting a user (whose
    FK cascade already removed their garden_member rows) — a garden only ever reaches zero
    members that way, since creation always adds an owner and explicit member-removal
    refuses to drop the last member. Caller still needs to db.commit().
    """
    db.execute(text(
        "DELETE FROM garden WHERE NOT EXISTS "
        "(SELECT 1 FROM garden_member WHERE garden_member.garden_id = garden.id)"
    ))
