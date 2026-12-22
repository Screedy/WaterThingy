FROM python:3.13-slim

# Install uv on the builder stage
COPY --from=ghcr.io/astral-sh/uv:0.11.22 /uv /uvx /usr/local/bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./

# --frozen: ensures that the lockfile is up to date and prevents changes to it
RUN uv sync --frozen --no-install-project --no-dev

COPY app ./app
COPY alembic.ini ./
COPY migrations ./migrations

RUN uv sync --frozen --no-dev

RUN useradd --system app
USER app

EXPOSE 8000

# Bring the database up to date first; the app does not start if that fails.
CMD ["sh", "-c", ".venv/bin/alembic upgrade head && exec .venv/bin/uvicorn app.app:app --host 0.0.0.0 --port 8000"]
