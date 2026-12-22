<p align="center">
  <img src="frontend/public/favicon.svg" width="88" height="88" alt="WaterThingy logo">
</p>

<h1 align="center">WaterThingy</h1>

<p align="center">
  A self-hosted garden &amp; plant tracker — and, eventually, an automated watering system.
</p>

<p align="center">
  <em>Status: Phase 1 — the web app, no hardware yet.</em>
</p>

---

## What it is

WaterThingy helps you keep track of what's growing where. It's built in phases: today it's
a focused **web app** for managing your plants; later phases add ESP32 sensor nodes, an MQTT
pipeline, and rules that water the garden for you (see the [roadmap](#roadmap)).

**What works today (Phase 1):**
- **Gardens** — create multiple gardens, switch between them; each garden's plants, pots and
  soil mixes are fully separate.
- **Per-garden access control** — a garden is only visible to its members; invite others by
  email from Settings.
- **Plants** — a shared species library plus your own planted instances (quantity, planted
  date, harvest window, health, notes).
- **Pots / containers** — track each container's shape, size, drainage and live volume; assign
  plants and a soil mix.
- **Soil mixes** — recipes with structured composition, drainage rating, and store-bought vs.
  home-made provenance.
- **Weather** — live conditions and a 4-day forecast per garden via [Open-Meteo](https://open-meteo.com/)
  (no API key), used now for display and later for watering decisions.
- **Accounts** — cookie-JWT auth with role-based access (admin / editor / viewer), profile &
  password management, light/dark mode, English + Czech UI.

The watering hardware, MQTT, and sensor history exist only in the schema and the roadmap for now.

## Tech stack

Three Docker services: **PostgreSQL**, a **FastAPI** backend, and an **nginx-served Vue 3 SPA**.
In production nginx serves the built SPA and reverse-proxies `/api/` to the backend (same origin,
so auth can use an httpOnly cookie with no CORS).

- **Backend** — FastAPI · SQLAlchemy 2.0 · `fastapi-users` · Python 3.13 · [uv](https://docs.astral.sh/uv/)
- **Frontend** — Vue 3 · Vite · Tailwind v4 · vue-router · Pinia · vue-i18n
- **Database** — PostgreSQL (raw SQL base schema, hand-written Alembic migrations)

Full rationale and the hardware/firmware plan live in [`docs/technology-stack.md`](docs/technology-stack.md).

## Running it

The app runs as three containers. Docker is the batteries-included path.

### Prerequisites
- **Docker + Docker Compose**
- For local (non-Docker) work: **Python 3.13 + uv**, and **Node 20.19+ / 22.12+**
  (⚠️ Node 25 breaks the Vite build — use Docker or a supported Node).

### First-time setup
The backend refuses to start without a JWT secret, so create your `.env` first:
```bash
cp .env.example .env
# generate a secret and paste it into .env as JWT_SECRET=...
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```
`.env` is gitignored — never commit it.

### Run the full stack
```bash
docker compose up -d --build                              # production: starts empty
docker compose -f docker-compose-dev.yml up -d --build    # development: with demo data
```
- App (SPA + API): http://localhost
- API directly: http://localhost:8000 · Swagger: http://localhost:8000/docs

**Production:** a new install has no accounts. Open the app and it asks you to **create the first account**, which
becomes the administrator. Do this before the server is reachable by others: until then, anyone who
opens it can.

**Development:** the same setup, plus a garden with plants, a fake ESP32 with readings, and the login
`admin@waterthingy.dev` / `changeme`. Never use this file on a real server. The demo data
(`db/dev/demo.sql`) only loads while there are no accounts, so it leaves existing data alone. Both files
use the same database volume, so keep production and development on separate machines.

Stop with `docker compose down`. The schema and starting data in `db/init/*.sql` load **only on first
init of an empty volume**. `docker compose down -v` resets to them (this **destroys all data**).

### Database migrations
`db/init/01_schema.sql` is version `0001` and no longer changes. Every later schema change is a
hand-written file in `backend/migrations/versions/`, and the backend applies new ones when it starts.
```bash
cd backend && uv run alembic revision --rev-id 0003 -m "what changes"   # then fill in upgrade()
```
Do not use `--autogenerate`: several tables have no models, so it would drop them.

**Back up** before updating:
```bash
docker compose exec -T db pg_dump -U waterthingy -Fc waterthingy > ~/waterthingy-$(date +%F).dump
```

**A database from before migrations** has to be marked once, after a backup. Until then the new
backend refuses to start and changes nothing.
```bash
docker compose build backend
docker compose run --rm backend .venv/bin/alembic stamp 0001
docker compose up -d
```

### Local development (optional)
```bash
# Backend — needs Postgres reachable + JWT_SECRET exported
docker compose up -d db
cd backend && uv sync
JWT_SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))") \
  uv run uvicorn app.app:app --reload

# Frontend — Vite dev server, proxies /api to :8000
cd frontend && npm install && npm run dev
```

### Tests
```bash
docker compose up -d db            # tests need Postgres
cd backend && uv sync --group dev
uv run pytest -q
```
Tests run against a disposable `waterthingy_test` database, so your dev data is untouched.

```bash
cd frontend && npm install && npm test   # no database needed
```

## Contributing

Contributions are welcome — both translations and code.

### Translate the app
The UI is fully internationalized and locales **auto-load** — adding a language is just adding
one file, no code change:

1. Copy `frontend/src/i18n/locales/en.json` to `frontend/src/i18n/locales/<code>.json`
   (2-letter code, e.g. `de.json`).
2. Set `"_meta": { "name": "…" }` to the language's own name (e.g. `Deutsch`) — that's what
   shows in the switcher.
3. Translate every value; keep the keys and `{placeholders}` unchanged.
4. Rebuild — the language appears automatically in the login + account switchers.

Full notes (plurals, enum fallbacks, what's intentionally not translated) are in
[`docs/translations.md`](docs/translations.md).

### Contribute code
1. Fork, branch off `main`, and keep the diff focused.
2. Match the surrounding style. Key conventions:
   - Backend deps via **uv**; frontend via **npm**.
   - Schema changes are hand-written Alembic migrations (see "Database migrations"), never edits
     to `db/init/01_schema.sql` and never `--autogenerate`: only ~half the tables have ORM models.
   - Run `uv run pytest -q` and `npm test` before opening a PR; add tests for new behavior.
3. If you touch auth or add a public endpoint, check/update
   [`docs/security-backlog.md`](docs/security-backlog.md).
4. Open a PR describing the change and how you verified it.

New to the codebase? [`CLAUDE.md`](CLAUDE.md) is the orientation doc — it explains the
architecture, the gotchas, and where things live.

## Project layout
```
backend/    FastAPI app (routers, models, auth, schemas) + pytest suite
frontend/   Vue 3 SPA (components, views, i18n locales)
db/init/    Raw SQL schema + starting data (loaded on first DB init)
db/dev/     Demo data for development
firmware/   ESP32 firmware — empty placeholder until Phase 2
docs/       Design notes, roadmap, translations, security backlog
```

## Roadmap

- **Phase 0** — Foundations (repo, stack, schema). ✅
- **Phase 1** — Web app, no hardware: plant/pot tracker + dashboard. ⬅ *current*
- **Phase 2** — One read-only ESP32 sensor node → broker → charts.
- **Phase 3** — Actuation: relay/pump/valve + manual "water now".
- **Phase 4** — Autonomy: rules from soil moisture, schedules, and forecast.
- **Phase 5** — Hardening & deployment: TLS, enclosure, OTA, backups, alerts.
- **Phase 6** — Extras: multiple zones, camera/timelapse, notifications.

Details for each phase: [`docs/developer-plan.md`](docs/developer-plan.md).

## License

No license has been chosen yet — all rights reserved by default until one is added. Open an
issue if you'd like to use the code.
