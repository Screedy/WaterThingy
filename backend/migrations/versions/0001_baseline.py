"""Baseline: the schema in db/init/01_schema.sql

New databases are created by db/init, which also marks them as being at this revision.
So this only runs on a database from before migrations, and it stops there on purpose:
that database has real data and should be backed up and marked by hand first.
"""

revision = "0001"
down_revision = None


def upgrade() -> None:
    raise SystemExit(
        "This database is not set up for migrations yet. Nothing was changed.\n"
        "Back it up, then mark it with `alembic stamp 0001`. See 'Database migrations' in README.md."
    )


def downgrade() -> None:
    raise SystemExit("0001 is the first version, there is nothing to go back to.")
