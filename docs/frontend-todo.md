# Frontend TODO

State: login, shared shell (`AppLayout`), and the core pages (Plants, Containers, Soil Mixes,
Settings) are done. Backend CRUD exists (`/species`, `/containers`, `/soil-mixes`, `/plants`,
`/species/import`, `/gardens`, `/settings`).

## Plumbing
- [x] `lib/api.js`: `get/post/patch/postForm/del` all present.
- [ ] Pinia stores for domain data — intentionally skipped so far: views fetch via `lib/api.js`
  directly and remount per garden (`<RouterView :key>`), so no shared store is needed yet. Add one
  if cross-view caching or optimistic updates become worth it.

## Pages (currently stub routes → DashboardView)
- [x] **Plants** (`/plants`) — `PlantsView`: species library + "my plants" instances, two-step
  add-plant (pick species → details + container), per-plant detail popup, sort. Includes the Species
  work below.
- [x] **Species** (in the Plants page) — browse the library, add custom species, Trefle search +
  import (`GET /species/search`, `POST /species/import`) with duplicate-blocking. No separate
  `/species` route — it lives inside Plants.
- [x] **Containers** (`/pots`) — `PotsView`: list with expand-to-detail, filter tabs (All/Pots/Boxes/Empty),
  capacity/housed/empty stats, create+edit+delete container (`POST/PATCH/DELETE /containers`), live volume
  calc, per-container **Manage plants** (assign/unassign with confirm), inline soil-mix create/edit.
  Still mocked: per-row **Zone** badge + watering-zone link (no `watering_zone` model), plant location line.
- [x] **Soil Mixes** (`/soil`) — `SoilMixesView`: list with expand-to-detail, filter tabs
  (All/Custom/Store-bought/Amended/Unused), in-use/unused stats, composition bar, containers-using,
  inline notes, two-step create/edit/delete modal (`SoilMixModal`). Backend has `category`,
  `composition` (jsonb `[{name,percent}]`), `brand`/`product_url`, `low|medium|high|very_high` drainage.
- [x] **Settings** (modal) — General; Profile (`PATCH /users/me`); **Gardens** (delete + per-garden
  members: assign an existing user by email + Viewer/Editor toggle + remove, owner-gated); **Users
  management** (app-admin only: list accounts, admin/user role toggle, remove, and email-invite a new
  person to the app via `/api/invites` → accept page at `/invite/:token`); Danger zone. Two-level model:
  app invite = a new account; garden membership = assigning an existing account to a garden.
  **Still placeholder:** Notifications.
- [ ] Dashboard — real content (still a ~14-line stub).

## Shared shell follow-ups
- [x] Theme (dark mode) toggle — in the account menu, persisted to `wt-dark`.
- [x] Garden name in the top bar — real, driven by `GET /api/gardens` + a working garden switcher.
- [x] Search box (top bar) — client-side over plants/containers/soil mixes (no backend
  endpoint needed); picking a result deep-links to that page with the item opened
  (`?open=<id>`, read by each view). Fixed-width, centered in its own header grid column.

## Forms
- [x] Enum `<select>`s from the DB CHECK lists (category, container_type, drainage, status, …) — wired
  in the built forms; `SelectInput.vue` standardizes the dropdown look.
- [x] Surface `403` (viewer role) / `401` from writes — mapped via `lib/errors.js` `apiMessage` and shown
  as toasts (e.g. `edit.errNoPermission`).

## Plant detail popup — mocked sections (not connected)
The `PlantsView` plant-detail popup shows real instance data, but these blocks are static mock-ups
(flagged with a "Demo" pill / `is-mock` class and a `ponytail:` comment in the template):
- [ ] **Pot conditions** (soil moisture / soil temp / light / last watered) + target-moisture bar — hardcoded
  demo values. Needs the sensor layer: `sensor` + `sensor_reading` tables exist in SQL but have no
  models/endpoints. Wire `GET /api/plants/{id}` (or a readings endpoint) → real readings; the target band
  comes from the container's `watering_zone` (`target_moisture_min/max_percent`, already seeded).
- [x] **"Open in Containers →"** link — deep-links to `/pots?open=<container-id>` (same
  mechanism as the top-bar search), which opens and scrolls to the container.
- [ ] **"Zone →"** link — `container.watering_zone_id` isn't exposed; add zone (number + name) to
  `ContainerSummary`/a join, then deep-link to the zone.
- [ ] Per-plant **photo** ("Add photo") — `image_url` lives on the species, not the instance; no instance
  photo column/upload yet.
- [ ] Plant **location** line (e.g. "Balcony · corner shelf") — `container.location_id` → `location` table
  not exposed in any summary.

## Later
- [x] Frontend tests (Vitest, `frontend/tests/`) — sign-in, ended sessions, first garden. Run `npm test`.
- [ ] Charts (uPlot/Chart.js) once sensor data exists (Phase 2+).
- [ ] First-time setup page. Right now a fresh install ships with a hardcoded seed admin
  (`admin@waterthingy.dev` / `changeme` from `db/init/02_seed.sql`) — fine for dev, not for
  a real deployment. A setup flow (shown when no admin exists / on first boot) would let the
  real owner set their own email + password + server name, replacing the seed.
