"""Alembic environment. Migrations are written by hand.

There is deliberately no target_metadata: several tables have no models, so
`alembic revision --autogenerate` would propose dropping them.
"""

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import settings

if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported: migrations look at the database.")

with create_engine(settings.sqlalchemy_url, poolclass=pool.NullPool).connect() as connection:
    context.configure(connection=connection, target_metadata=None)
    with context.begin_transaction():
        context.run_migrations()
