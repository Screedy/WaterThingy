# WaterThingy

## Architecture: three tiers
Conceptually you have a field node, a message broker, and a server with the brains. Here's how they fit together:Read top-down: the field node senses and actuates, talks to your server over MQTT, and the server holds the brains, the database, and the dashboard — with external APIs feeding reference data in.

![architecture](pictures/image.png)

## Technology stack
**Server / API — FastAPI (Python).** It's clean, async (which suits a stream of sensor messages), auto-generates API docs, and is easy to restructure later — which matches your "secure and easy to modify" goal. The one strong alternative worth knowing: Django + Django REST Framework, whose built-in admin panel gives you a free CRUD interface for managing plants and pots without building any UI. The trade-off is FastAPI is leaner and better for the device/real-time side, while Django saves you UI work upfront but is heavier. If the plant tracker's CRUD is the bulk of your effort, Django's admin is genuinely tempting; if the sensor pipeline is the interesting part, go FastAPI.

**Device ↔ server — MQTT, via a Mosquitto broker on your server.** This is the canonical IoT pattern: the device publishes readings and subscribes to a "water now" command topic. It's lightweight, survives flaky garden WiFi, and handles the command direction cleanly. Secure it with TLS (port 8883) and per-device credentials — never run it open. The simpler alternative, if a broker feels like too much to start: plain HTTPS where the device POSTs readings every few minutes and polls a commands endpoint. Fewer moving parts, but wasteful and clumsier for "water right now." I'd start on HTTPS only if MQTT feels intimidating, then graduate.

**Database — PostgreSQL.** You actually have two data shapes here: relational config (plants, pots, species, schedules) and time-series (a continuous stream of moisture/light/temp readings). Postgres handles both; if the readings table grows large, add the TimescaleDB extension for efficient time-series queries without leaving Postgres. Don't reach for a separate InfluxDB unless you outgrow this. Honestly, for the first weeks, even SQLite is fine and removes a service to manage — start there if you want minimum friction.

**Frontend — Vue 3 single-page app (Vite + Tailwind CSS).** The SPA uses `vue-router` for routing and Pinia for state; authentication is cookie-JWT via `fastapi-users` (httpOnly cookie, same-origin). In production an nginx container serves the built static assets and reverse-proxies `/api/` to the FastAPI backend; in dev, Vite proxies `/api` to the backend. For sensor-history charts, a small library such as uPlot or Chart.js is the planned addition.

**Firmware — this is a useful shortcut: use ESPHome.** Instead of hand-writing C++, you describe the ESP32 in YAML (sensors, the pump output, OTA updates, MQTT) and it compiles robust firmware for you. Crucially, ESPHome can talk to a plain Mosquitto broker — you do not need Home Assistant — so you keep your custom backend while getting battle-tested, easily-modifiable, over-the-air-updatable firmware. If you'd rather write code, Arduino-framework C++ or MicroPython on the ESP32 are both fine.

## Hardware
The microcontroller is an easy call: an ESP32 dev board (e.g. ESP32-WROOM-32). WiFi is built in, it has plenty of analog inputs, and the ecosystem is enormous. If your garden is far from the router, get a variant with a U.FL external-antenna connector and add a small antenna — WiFi range is one of the most common ways these projects fail.
For sensors, a few choices matter more than others:

Soil moisture: buy capacitive sensors, never resistive. Resistive probes pass current through wet soil and corrode within weeks. Capacitive v1.2 sensors are cheap and last far longer — though even these benefit from sealing the exposed electronics with conformal coating or heat-shrink, since they sit outdoors.
Light: a BH1750 digital lux sensor (I²C) gives you calibrated "how much sun" readings, which is much more useful than a raw photoresistor.
Temperature/humidity: an SHT31 (I²C, accurate, durable) for air, and a waterproof DS18B20 probe for soil temperature.
Optional but smart: a water-flow sensor on the pump line (confirms watering actually happened and flags clogs/leaks) and a tank level sensor (float switch or ultrasonic) so you don't run a pump dry.

For the watering itself, decide based on your water source. A 12 V diaphragm pump drawing from a rain barrel suits gardens with no pressurized line; a 12 V solenoid valve suits a pressurized or gravity-fed line. For multiple pots/zones, the scalable pattern is one pump plus several solenoid valves on a manifold rather than many pumps.
One electrical point that's important for correctness and not just safety: do not drive a pump or valve directly from an ESP32 pin. The GPIO can't supply the current, and the inductive kick will damage the board. Put a relay module (beginner-friendly, optocoupled) or a MOSFET driver with a flyback diode between the ESP32 and the pump/valve.
Power is a real design fork. Pumps need real current, so if mains power reaches your garden, use a mains adapter for the actuator node — it's by far the most reliable. Battery-plus-solar is lovely for sensing nodes (ESP32 deep-sleep, wake every 15 minutes, report, sleep) but awkward for pumps. A clean architecture that falls out of this: battery/solar sensor nodes that just report, and one mains-powered pump-controller node that does the watering. Finally, house everything in an IP65+ enclosure with cable glands — water ingress kills more garden electronics than anything else.

## Plant data API
Use an API and cache it; don't scrape. Scraping is fragile and usually against terms of service when a free API exists. The best current free option is Perenual — its API covers watering, sunlight, growth, pests and diseases across plant species, and its v2 endpoints add fields like watering period, average volume requirements, sunlight duration and temperature tolerance, which is exactly your reference data. The free tier is rate-limited, so the right pattern is: look a plant up once, store the data in your own database, and let yourself edit/override fields. That makes you independent of the API at runtime. PerenualPerenual
A cautionary note that reinforces the "cache locally" point: Trefle, the other commonly-cited free botanical API, has a much larger taxonomic dataset but has been unreliable — there are open reports of its search API returning 500 errors as recently as mid-2025. It is open-source with a downloadable data dump, so a network engineer could self-host it for full control, but I wouldn't depend on the hosted service. Treat Perenual as primary, your own DB as the source of truth. GitHub
Add one more free source: Open-Meteo for weather (no API key required). Knowing rain is forecast lets the system skip watering and adjust for hot/dry spells — a big practical win for very little code.

## How to develop

> The app runs as three containers — Postgres, the FastAPI backend, and an
> nginx-served frontend that proxies `/api/` to the backend.

### Prerequisites
- **Docker + Docker Compose** — the primary, batteries-included path.
- For local (non-Docker) work: **Python 3.13 + [uv](https://docs.astral.sh/uv/)** and
  **Node 20.19+ or 22.12+**.

### First-time setup
The backend refuses to start without a JWT secret, so create your `.env` first:
```bash
cp .env.example .env
# generate a secret and put it in .env as JWT_SECRET=...
python3 -c "import secrets; print(secrets.token_urlsafe(48))"
```
`.env` is gitignored — never commit it.

### Run the full stack (recommended)
```bash
docker compose up -d --build
```
- App (SPA + API): http://localhost
- API directly: http://localhost:8000 · Swagger docs: http://localhost:8000/docs
- Postgres: localhost:5432

Default dev login: **`admin@waterthingy.local` / `changeme`** (change before any real deployment).

Stop with `docker compose down`. The schema + seed in `db/init/*.sql` load automatically
**only on first init of an empty volume** — to re-apply after editing them, reset the
volume with `docker compose down -v` (this **destroys** all data).

### Backend only (local, optional)
```bash
cd backend
uv sync
# needs Postgres reachable and JWT_SECRET exported:
docker compose up -d db
JWT_SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(48))") \
  uv run uvicorn app.app:app --reload
```

### Frontend only (local, optional)
```bash
cd frontend
npm install
npm run dev      # Vite dev server, proxies /api to localhost:8000
```
Requires Node 20.19+/22.12+. **Node 25 currently breaks the Vite 8 / rolldown build**
(`ERR_PACKAGE_PATH_NOT_EXPORTED`) on this toolchain — use Docker or a supported Node if
you hit it.

### Running tests
Backend (pytest):
```bash
docker compose up -d db          # tests need Postgres
cd backend
uv sync --group dev              # installs pytest + httpx
uv run pytest -q
```
The suite creates a disposable `waterthingy_test` database (loaded from `db/init`), so
your dev data is never touched. It covers the auth flow (login, remember-me cookie
lifetimes, `/users/me` gating, logout) and the public `/api/instance` endpoint.

Frontend tests are not set up yet (deferred — see below).

### Security & follow-ups
Known vulnerabilities and hardening TODOs are tracked in
[`docs/security-backlog.md`](docs/security-backlog.md).

## Development plan, in phases
Phase 0 — Foundations. Set up a single repository (`backend/`, `frontend/`, `firmware/`, `db/`, `docs/`), pick your stack, and sketch the database schema (plants, pots, the plant↔pot relationship for mixed pots, sensor-readings, watering-events).
Phase 1 — Web app, no hardware. Build the plant/pot tracker CRUD and the dashboard, pull reference data from Perenual into your DB, and get charts rendering from fake/seeded readings. This de-risks the whole software side and is motivating because you have a real app quickly.
Phase 2 — One read-only sensor node. A single ESP32 with the capacitive moisture and BH1750 sensors on your bench, publishing to the broker, stored and charted. Validates the whole comms-and-data pipeline before water is involved.
Phase 3 — Actuation. Add the relay/MOSFET and pump/valve. Implement a manual "water now" button in the dashboard that flows through MQTT to the device. Test with actual water. Build in safety from the first watering: a hard maximum run-time, and ideally flow confirmation.
Phase 4 — Autonomy. Server-side rules that decide watering from soil-moisture thresholds, schedules, and the weather forecast. Start with simple thresholds; keep a manual override and a "dry-run" mode that logs what it would do without running the pump.
Phase 5 — Hardening and deployment. TLS everywhere, authentication, weatherproof enclosure, OTA firmware updates, database backups, and alerts (node offline, tank empty, "moisture didn't rise after watering" = clog or leak). Then install it in the garden.
Phase 6 — Extras. Multiple zones/nodes, a camera/timelapse, fertilizer tracking, mobile-friendly UI, notifications.