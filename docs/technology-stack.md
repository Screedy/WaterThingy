# Technology stack

## Server / API — FastAPI (Python)

It's clean, async (which suits a stream of sensor messages), auto-generates API docs, and is easy to restructure later — which matches your "secure and easy to modify" goal. The one strong alternative worth knowing: Django + Django REST Framework, whose built-in admin panel gives you a free CRUD interface for managing plants and pots without building any UI. The trade-off is FastAPI is leaner and better for the device/real-time side, while Django saves you UI work upfront but is heavier. If the plant tracker's CRUD is the bulk of your effort, Django's admin is genuinely tempting; if the sensor pipeline is the interesting part, go FastAPI.

## Device ↔ server — MQTT, via a Mosquitto broker on your server

This is the canonical IoT pattern: the device publishes readings and subscribes to a "water now" command topic. It's lightweight, survives flaky garden WiFi, and handles the command direction cleanly. Secure it with TLS (port 8883) and per-device credentials — never run it open. The simpler alternative, if a broker feels like too much to start: plain HTTPS where the device POSTs readings every few minutes and polls a commands endpoint. Fewer moving parts, but wasteful and clumsier for "water right now." I'd start on HTTPS only if MQTT feels intimidating, then graduate.

## Database — PostgreSQL

You actually have two data shapes here: relational config (plants, pots, species, schedules) and time-series (a continuous stream of moisture/light/temp readings). Postgres handles both; if the readings table grows large, add the TimescaleDB extension for efficient time-series queries without leaving Postgres. Don't reach for a separate InfluxDB unless you outgrow this. Honestly, for the first weeks, even SQLite is fine and removes a service to manage — start there if you want minimum friction.

## Frontend — Vue 3 single-page app (Vite + Tailwind)

The dashboard is a Vue 3 SPA built with Vite, styled with Tailwind v4, routed with `vue-router`, and using Pinia for state and `vue-i18n` for translations (English + Czech today). Auth is cookie-JWT via `fastapi-users` — an httpOnly cookie over the same origin, so there's no CORS to manage. In production an nginx container serves the built static assets and reverse-proxies `/api/` to the FastAPI backend; in dev, Vite proxies `/api` to the backend instead.

This replaced the originally-sketched "server-rendered templates + HTMX" approach: once the plant/pot tracker grew interactive (multi-step modals, live volume calc, per-garden switching), a real SPA was the better fit. A small charting library (uPlot or Chart.js) is the planned addition for sensor history in a later phase.

## Firmware — this is a useful shortcut: use ESPHome

Instead of hand-writing C++, you describe the ESP32 in YAML (sensors, the pump output, OTA updates, MQTT) and it compiles robust firmware for you. Crucially, ESPHome can talk to a plain Mosquitto broker — you do not need Home Assistant — so you keep your custom backend while getting battle-tested, easily-modifiable, over-the-air-updatable firmware. If you'd rather write code, Arduino-framework C++ or MicroPython on the ESP32 are both fine.
