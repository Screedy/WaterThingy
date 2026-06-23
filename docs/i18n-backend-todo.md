# Backend i18n — TODO

The **frontend** is fully translatable (see `docs/translations.md`). A few user-facing
strings still originate in the **backend** as `detail` text and are English-only. They're
edge-case errors, so they were left for a later pass.

## Strings to localize
Returned as HTTP error `detail` from `backend/app/routers/`:
- `species.py` — import dedup (409): `"This species is already in your library."`
- `species.py` — delete in use (409): `"{n} plant(s) use this species — remove them first."` (has a count)
- `species.py` / `integrations/trefle.py` — Trefle not configured (503): `"Trefle import is not configured (set TREFLE_API_KEY)."`
- `containers.py` — `"garden_id does not exist"`, `"Multiple gardens exist; specify garden_id."`, etc.
- Generic `"… not found"` / `"… does not exist"` validation messages.

Note: the frontend already **re-maps most of these by HTTP status** to translated copy
(`trefleError`, the edit/delete handlers in `PlantsView.vue`), so the backend English text
is rarely shown. The main exception is the delete-in-use 409, whose message (with the
count) is surfaced verbatim in the toast.

## Recommended approach
Pick one:
1. **Error codes** — return a stable `code` (e.g. `species_in_use`) plus structured data
   (`{ count }`) instead of a prose `detail`; the frontend maps `code` → translated text
   with interpolation. Cleanest; keeps all copy in the locale files.
2. **`Accept-Language`** — translate `detail` server-side from the request's language
   header. Requires a backend i18n catalog (e.g. per-locale message dicts) and only helps
   API consumers that send the header.

Option 1 fits the current architecture best (the frontend already branches on status).
