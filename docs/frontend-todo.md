# Frontend TODO

State: login + shared shell (`AppLayout` sidebar/top bar) done. Everything below is open.
Backend CRUD already exists (`/species`, `/containers`, `/soil-mixes`, `/plants`, `/species/import`).

## Plumbing
- [ ] `lib/api.js`: add `del(path)` (DELETE) — only `get/post/patch/postForm` exist.
- [ ] Pinia stores (or composables) for species, containers, soil mixes, plant instances.

## Pages (currently stub routes → DashboardView)
- [ ] **Plants** (`/plants`) — list + "assign plant to pot" form (`POST /plants`). Design in `Downloads/Plants v2 _light_.html`.
- [x] **Containers** (`/pots`) — `PotsView`: list with expand-to-detail, filter tabs (All/Pots/Boxes/Empty),
  capacity/housed/empty stats, create+edit+delete container (`POST/PATCH/DELETE /containers`), and per-container
  **Add plant** (2-step assign wizard: pick an unpotted plant → set date planted + notes → `PATCH /plants/{id}`).
  Mocked: per-row **Zone** badge + footer watering-zone link + the add-plant "Zone" field (no `watering_zone`
  model), plant location line. Omitted: create-soil-mix (`POST /soil-mixes` — do inline in the container form or a
  Soil page later).
- [x] **Soil Mixes** (`/soil`) — `SoilMixesView`: list with expand-to-detail, filter tabs
  (All/Custom/Store-bought/Amended/Unused), in-use/unused stats, composition bar, containers-using,
  inline notes, and a two-step create/edit/delete modal (`SoilMixModal`). Backend gained `category`,
  `composition` (jsonb `[{name,percent}]`), `brand`/`product_url`, and a `low|medium|high|very_high`
  drainage scale on `soil_mix`.
- [ ] **Species** (`/species`) — list, add custom (`POST /species`), Trefle search + import (`GET /species/search`, `POST /species/import`).
- [ ] **Settings** (`/settings`) — server name, account; low priority.
- [ ] Dashboard — real content (replace placeholder).

## Shared shell follow-ups
- [ ] Theme (dark mode) toggle — login page already persists `wt-login-dark`; reuse if wanted.
- [ ] Top-bar breadcrumb garden name is hardcoded "Balcony Garden" — no garden endpoint yet (add `GET /api/gardens` or fold into `/api/instance`).
- [ ] Search box (top bar) — needs a backend search endpoint first.

## Forms
- [ ] Enum `<select>`s from the DB CHECK lists: category, container_type, drainage, water_retention, status, health_status. (Mirror the `Literal`s in `backend/app/schemas/`.)
- [ ] Surface `403` (viewer role) and `401` from writes as inline errors.

## Plant detail popup — mocked sections (not connected)
The `PlantsView` plant-detail popup shows real instance data, but these blocks are static mock-ups
(flagged with a "Demo" pill / `is-mock` class and a `ponytail:` comment in the template):
- [ ] **Pot conditions** (soil moisture / soil temp / light / last watered) + target-moisture bar — hardcoded
  demo values. Needs the sensor layer: `sensor` + `sensor_reading` tables exist in SQL but have no
  models/endpoints. Wire `GET /api/plants/{id}` (or a readings endpoint) → real readings; the target band
  comes from the container's `watering_zone` (`target_moisture_min/max_percent`, already seeded).
- [ ] **"Open in Containers →"** link — needs the Pots/Containers page (route + view) to exist, then link to it.
- [ ] **"Zone →"** link — `container.watering_zone_id` isn't exposed; add zone (number + name) to
  `ContainerSummary`/a join, then deep-link to the zone.
- [ ] Per-plant **photo** ("Add photo") — `image_url` lives on the species, not the instance; no instance
  photo column/upload yet.
- [ ] Plant **location** line (e.g. "Balcony · corner shelf") — `container.location_id` → `location` table
  not exposed in any summary.

## Later
- [ ] Frontend tests (Vitest) — blocked locally by Node 25 / Vite-rolldown; run in Docker/CI.
- [ ] Charts (uPlot/Chart.js) once sensor data exists (Phase 2+).
