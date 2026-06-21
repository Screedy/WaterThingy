# Development plan, in phases

## Phase 0

Foundations. Set up a single repository with /server, /firmware, and /docs folders, pick your stack, and sketch the database schema (plants, pots, the plant↔pot relationship for mixed pots, sensor-readings, watering-events).

## Phase 1

Web app, no hardware. Build the plant/pot tracker CRUD and the dashboard, pull reference data from Perenual into your DB, and get charts rendering from fake/seeded readings. This de-risks the whole software side and is motivating because you have a real app quickly.

## Phase 2

One read-only sensor node. A single ESP32 with the capacitive moisture and BH1750 sensors on your bench, publishing to the broker, stored and charted. Validates the whole comms-and-data pipeline before water is involved.

## Phase 3

Actuation. Add the relay/MOSFET and pump/valve. Implement a manual "water now" button in the dashboard that flows through MQTT to the device. Test with actual water. Build in safety from the first watering: a hard maximum run-time, and ideally flow confirmation.

## Phase 4

Autonomy. Server-side rules that decide watering from soil-moisture thresholds, schedules, and the weather forecast. Start with simple thresholds; keep a manual override and a "dry-run" mode that logs what it would do without running the pump.

## Phase 5

Hardening and deployment. TLS everywhere, authentication, weatherproof enclosure, OTA firmware updates, database backups, and alerts (node offline, tank empty, "moisture didn't rise after watering" = clog or leak). Then install it in the garden.

## Phase 6

Extras. Multiple zones/nodes, a camera/timelapse, fertilizer tracking, mobile-friendly UI, notifications.
