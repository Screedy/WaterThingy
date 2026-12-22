"""Migrations on a database from before Alembic (unmarked, with the hand-made constraint names)."""

import psycopg
import pytest
from alembic import command

from tests.conftest import ALEMBIC, TEST_DB, _admin_dsn


def _names(conn):
    return {r[0] for r in conn.execute("SELECT conname FROM pg_constraint")}


def test_old_database_must_be_marked_then_gets_the_new_names(_test_database):
    with psycopg.connect(_admin_dsn(TEST_DB), autocommit=True) as conn:
        conn.execute("ALTER TABLE soil_mix RENAME CONSTRAINT soil_mix_category_check TO soil_mix_category_chk")
        conn.execute("DROP TABLE alembic_version")

        with pytest.raises(SystemExit, match="Nothing was changed"):
            command.upgrade(ALEMBIC, "head")
        assert "soil_mix_category_chk" in _names(conn)

        command.stamp(ALEMBIC, "0001")
        command.upgrade(ALEMBIC, "head")
        assert "soil_mix_category_check" in _names(conn)
        assert "soil_mix_category_chk" not in _names(conn)
