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
        # Never include str(exc): it holds the full URL, API key included.
        reason = (f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError)
                  else type(exc).__name__)
        raise TrefleError(f"Trefle request failed: {reason}") from exc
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


def _name(value):
    """Some Trefle fields (e.g. family on the detail endpoint) are objects
    {id, name, …} rather than plain strings — pull the name when so."""
    if isinstance(value, dict):
        return value.get("name")
    return value


def _bucket(value, thresholds, labels):
    """Map a Trefle 0–9 ordinal scale onto our enum/text labels.

    `labels` has one more entry than `thresholds`; the first threshold the value
    is <= picks the label, else the last. Returns None for a missing value.
    """
    if value is None:
        return None
    for threshold, label in zip(thresholds, labels):
        if value <= threshold:
            return label
    return labels[-1]


# Trefle stores light/humidity/nutriments/salinity as 0–9 ordinal scales.
_LIGHT_TO_SUN = ([2, 4, 6], ["shade", "partial_shade", "partial_sun", "full_sun"])
_HUMIDITY_TO_MOISTURE = ([1, 3, 6, 8], ["dry", "slightly_dry", "moderate", "moist", "wet"])
_HUMIDITY_TO_WATER = ([3, 6], ["low", "medium", "high"])
_NUTRIMENTS_TO_NOTE = ([3, 6], [
    "Prefers lean soil — feed sparingly.",
    "Average feeder.",
    "Hungry plant — prefers nutrient-rich soil; feed regularly.",
])
_SALINITY_TO_NOTE = ([0, 4], [
    "Not salt-tolerant.",
    "Some salt tolerance.",
    "Salt-tolerant.",
])


def fetch_species(trefle_id: int) -> SpeciesCreate:
    """Fetch one plant and map it to a SpeciesCreate (with care profile).

    Trefle's ordinal 0–9 scales (light, soil_humidity, soil_nutriments,
    soil_salinity) are bucketed onto our enum/text fields; unit fields (pH, °C,
    cm) are taken directly. `growth_rate` stays unset — Trefle has no source for
    it. All extraction is guarded so a missing/odd field yields None, not a raise.
    """
    data = _get(f"/plants/{trefle_id}", {}).get("data")
    if not data:
        raise TrefleError(f"Trefle plant {trefle_id} not found.")

    main_species = data.get("main_species") or {}
    growth = main_species.get("growth") or {}
    specifications = main_species.get("specifications") or {}

    soil_humidity = growth.get("soil_humidity")
    # care_notes combines Trefle's free-text description with the salinity note.
    care_notes = " ".join(
        bit
        for bit in (growth.get("description"), _bucket(growth.get("soil_salinity"), *_SALINITY_TO_NOTE))
        if bit
    ) or None

    care = CareProfileCreate(
        sun_requirement=_bucket(growth.get("light"), *_LIGHT_TO_SUN),
        water_requirement=_bucket(soil_humidity, *_HUMIDITY_TO_WATER),
        soil_moisture_preference=_bucket(soil_humidity, *_HUMIDITY_TO_MOISTURE),
        ph_min=growth.get("ph_minimum"),
        ph_max=growth.get("ph_maximum"),
        temperature_min_c=_nested(growth, "minimum_temperature", "deg_c"),
        temperature_max_c=_nested(growth, "maximum_temperature", "deg_c"),
        mature_height_cm=_as_int(_nested(specifications, "average_height", "cm")),
        mature_spread_cm=_as_int(_nested(growth, "spread", "cm")),
        spacing_cm=_as_int(_nested(growth, "row_spacing", "cm")),
        fertilizing_notes=_bucket(growth.get("soil_nutriments"), *_NUTRIMENTS_TO_NOTE),
        care_notes=care_notes,
        source_name="Trefle",
        source_url=f"{settings.trefle_base_url}/plants/{trefle_id}",
        source_confidence="medium",
    )

    return SpeciesCreate(
        common_name=_name(data.get("common_name")) or _name(data.get("scientific_name")) or "Unknown",
        latin_name=_name(data.get("scientific_name")),
        family=_name(data.get("family")),
        category=None,  # Trefle has no direct mapping to our category enum
        notes=None,
        image_url=data.get("image_url"),
        trefle_id=trefle_id,
        care_profile=care,
    )
