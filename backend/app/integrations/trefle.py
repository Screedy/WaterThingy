"""Trefle (https://trefle.io) plant-reference client.

Sync `httpx` wrapper so the species router stays sync (it writes via the sync
SQLAlchemy session). When no API key is configured, calls raise
``TrefleNotConfigured`` and the router translates that to a 503.
"""

import httpx

from app.core.config import settings
from app.schemas.plants import CareProfileCreate, SpeciesCreate, TreflePlant


class TrefleNotConfigured(RuntimeError):
    """Raised when TREFLE_API_KEY is not set."""


class TrefleError(RuntimeError):
    """Raised when the Trefle API call fails."""


def _require_key() -> str:
    if not settings.trefle_api_key:
        raise TrefleNotConfigured("Trefle import is not configured (set TREFLE_API_KEY).")
    return settings.trefle_api_key


def _get(path: str, params: dict) -> dict:
    token = _require_key()
    try:
        resp = httpx.get(
            f"{settings.trefle_base_url}{path}",
            params={**params, "token": token},
            timeout=10.0,
        )
        resp.raise_for_status()
    except httpx.HTTPError as exc:  # network error, timeout, non-2xx
        raise TrefleError(f"Trefle request failed: {exc}") from exc
    return resp.json()


def search(query: str) -> list[TreflePlant]:
    """Search Trefle by common/scientific name."""
    data = _get("/plants/search", {"q": query})
    results = []
    for item in data.get("data", []):
        results.append(
            TreflePlant(
                trefle_id=item["id"],
                common_name=item.get("common_name"),
                scientific_name=item.get("scientific_name"),
                family=item.get("family"),
                image_url=item.get("image_url"),
            )
        )
    return results


def _nested(obj, *path):
    """Safely walk a chain of dict keys; returns None if any step is missing."""
    cur = obj
    for key in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur


def _as_int(value):
    """Coerce a numeric value to int (our *_cm columns are integers)."""
    if isinstance(value, (int, float)):
        return int(round(value))
    return None


def fetch_species(trefle_id: int) -> SpeciesCreate:
    """Fetch one plant and map it to a SpeciesCreate (with care profile).

    Only fields whose Trefle representation maps cleanly to our columns are
    populated. The CHECK-constrained text enums (sun_requirement,
    water_requirement, soil_moisture_preference, growth_rate) are deliberately
    left unset: Trefle expresses these as numeric scales / free-text whose values
    don't match our allowed enum values, and inserting a non-matching value would
    violate the DB CHECK constraints. All extraction is guarded so a missing or
    differently-shaped field yields None rather than raising.
    """
    data = _get(f"/plants/{trefle_id}", {}).get("data")
    if not data:
        raise TrefleError(f"Trefle plant {trefle_id} not found.")

    main_species = data.get("main_species") or {}
    growth = main_species.get("growth") or {}
    specifications = main_species.get("specifications") or {}

    care = CareProfileCreate(
        ph_min=growth.get("ph_minimum"),
        ph_max=growth.get("ph_maximum"),
        temperature_min_c=_nested(growth, "minimum_temperature", "deg_c"),
        temperature_max_c=_nested(growth, "maximum_temperature", "deg_c"),
        mature_height_cm=_as_int(_nested(specifications, "average_height", "cm")),
        mature_spread_cm=_as_int(_nested(growth, "spread", "cm")),
        spacing_cm=_as_int(_nested(growth, "row_spacing", "cm")),
        care_notes=growth.get("description"),
        source_name="Trefle",
        source_url=f"{settings.trefle_base_url}/plants/{trefle_id}",
        source_confidence="medium",
    )

    return SpeciesCreate(
        common_name=data.get("common_name") or data.get("scientific_name") or "Unknown",
        latin_name=data.get("scientific_name"),
        family=data.get("family"),
        category=None,  # Trefle has no direct mapping to our category enum
        notes=None,
        care_profile=care,
    )
