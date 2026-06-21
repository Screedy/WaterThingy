import functools
import tomllib
from pathlib import Path


@functools.lru_cache
def get_app_version() -> str:
    """Application version, read once from pyproject.toml (single source of truth).

    pyproject.toml sits at the project root (``backend/``), two levels above this
    file, and is copied to ``/app/pyproject.toml`` in the container image.
    Bump ``[project].version`` there and the value propagates everywhere.
    """
    pyproject = Path(__file__).resolve().parents[2] / "pyproject.toml"
    try:
        with pyproject.open("rb") as f:
            return tomllib.load(f)["project"]["version"]
    except (OSError, KeyError):
        return "0.0.0"
