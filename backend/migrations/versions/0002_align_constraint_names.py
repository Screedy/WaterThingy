"""Give three constraints the same names as in db/init/01_schema.sql

They were added by hand in databases from before migrations. New databases already
have the right names, so nothing happens there.
"""

from alembic import op
from sqlalchemy import text

revision = "0002"
down_revision = "0001"

RENAMES = [
    ("soil_mix", "soil_mix_category_chk", "soil_mix_category_check"),
    ("soil_mix", "soil_mix_drainage_chk", "soil_mix_drainage_check"),
    ("plant_instance", "plant_instance_garden_fk", "plant_instance_garden_id_fkey"),
]


def upgrade() -> None:
    find = text("SELECT 1 FROM pg_constraint WHERE conrelid = CAST(:t AS regclass) AND conname = :n")
    for table, old, new in RENAMES:
        if op.get_bind().execute(find, {"t": table, "n": old}).first():
            op.execute(f"ALTER TABLE {table} RENAME CONSTRAINT {old} TO {new}")


def downgrade() -> None:
    pass  # the old names were an accident, and 0001 works with either
