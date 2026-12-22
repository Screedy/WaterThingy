# Data Model

This document defines the first-version database model for the WaterThingy
autonomous watering system and plant tracker. It matches the schema created by
`db/init/01_schema.sql` plus the migrations in `backend/migrations/versions/`.

**Stack:** PostgreSQL 18 · FastAPI · SQLAlchemy 2.0 · raw SQL base schema + Alembic migrations ·
Pydantic (validation/serialisation).

## Design goals

- Track real plants, not only plant species.
- Track containers/pots/beds separately from plants.
- Water by physical watering zones, not by individual plants.
- Keep sensor readings historical.
- Log every watering action.
- Allow plant-care data to be imported, edited, and overridden locally.
- Keep the model simple enough for the MVP.

## Implementation conventions

These conventions hold across every table in the schema:

- **Primary keys** are `uuid`, defaulting to `uuidv7()` (built into PostgreSQL
  18). On PostgreSQL < 18 substitute `gen_random_uuid()`.
- **Timestamps** are `timestamptz` and stored in UTC. The human-facing timezone
  lives on `garden.timezone` (an IANA name such as `Europe/Prague`) and is
  applied only for display/scheduling logic.
- **`created_at` / `updated_at`** default to `now()`. `updated_at` is maintained
  by a shared `set_updated_at()` trigger on every table that has the column, so
  it stays correct regardless of whether a row is written by the API, by psql,
  or by an admin tool.
- **Enum-like fields** are stored as `text` with `CHECK` constraints rather than
  native PostgreSQL `ENUM` types. This keeps them readable and lets you add
  values by altering one constraint instead of fighting `ALTER TYPE`. They map
  cleanly onto Python `enum.Enum` classes in Pydantic/SQLAlchemy.
- **Network fields** use native types: `device.ip_address` is `inet` and
  `device.mac_address` is `macaddr`, so they validate format at the DB layer.
- **`sensor_reading.metadata_json`** is `jsonb`.
- **Append-only tables** (`sensor_reading`, `watering_event`) have only
  `created_at`, no `updated_at` — they are logs, not mutable records.
- **Range CHECKs** enforce sane values: percentages 0–100, pH 0–14, durations
  ≥ 0, and ordered pairs (`*_min <= *_max`).
- **Table names** are singular `snake_case` (`plant_instance`, `watering_zone`,
  `sensor_reading`). Pluralise if you prefer; just keep SQLAlchemy models in sync.

## Core concepts

```text
PlantSpecies      = general plant type, e.g. Basil, Tomato
PlantInstance     = your actual plant, e.g. Basil on balcony
Container         = pot, planter, raised bed, greenhouse bed
WateringZone      = physical watering area controlled by valve/pump
Device            = ESP32 or other controller/sensor node
Sensor            = soil moisture, light, temperature, humidity,...
SensorReading     = measured value from a sensor at a time
Actuator          = valve, pump, relay, MOSFET output
WateringEvent     = watering action, manual or automatic
AutomationRule    = rule deciding when/how to water
SoilMix           = potting mix used in containers
PlantCareProfile  = care requirements for a plant species
Observation       = manual plant note/photo/growth record
```

## Entity relationships

```text
PlantSpecies 1 ── *  PlantInstance        (instance.species required)
PlantSpecies 1 ── 0..1 PlantCareProfile   (profile optional, one per species)

Container 0..1 ── *  PlantInstance        (instance.container optional)
Container 0..1 ── 1  WateringZone         (container.zone optional)
Container 0..1 ── 1  Location             (container.location optional)
Container 0..1 ── 1  SoilMix              (container.soil_mix optional)

Garden 1 ── *  PlantInstance              (instance.garden required)
Garden 1 ── *  SoilMix                    (mix.garden required)
Garden * ── *  AppUser                    (through GardenMember)
PlantSpecies * ── * PlantTag              (through PlantSpeciesTag)

WateringZone 1 ── *  Container
WateringZone 1 ── *  Sensor               (sensor.zone optional)
WateringZone 1 ── *  Actuator             (actuator.zone optional)
WateringZone 1 ── *  WateringEvent        (event.zone required)
WateringZone 1 ── *  AutomationRule       (deferred)

Device 1 ── *  Sensor
Device 1 ── *  Actuator
Device 1 ── *  WateringEvent              (event.device optional)
Device 0..1 ── * WateringZone             (zone.device optional)

Sensor 1 ── *  SensorReading
PlantInstance 1 ── * Observation          (deferred)
```

## Schema management

- `db/init/01_schema.sql` and `02_base.sql` (tags, common species) are mounted into the
  postgres container at `/docker-entrypoint-initdb.d`. **They run once**, only
  on the first init of an empty `pgdata` volume. To re-bootstrap during early
  development: `docker compose down -v` (this destroys the volume), then `up`.
- `db/dev/demo.sql` holds the demo data. `docker-compose-dev.yml` loads it into a new install.
- `01_schema.sql` is frozen as Alembic version `0001`. **Do not edit it**; use a
  migration for all schema changes. The init scripts bootstrap a fresh database,
  and Alembic carries any database forward from there when the backend starts.
- The **deferred models** below are intended to arrive as Alembic migrations
  when their phase is reached, not by editing `01_schema.sql`.

## Recommended backend module layout

This is the target. Today `models/` has `user.py`, `instance.py`, `plants.py` and
`containers.py` (with soil mixes); the other tables have no ORM model yet.

A package layout under `backend/app/` (FastAPI + SQLAlchemy), grouped by domain:

```text
app/
  models/       SQLAlchemy ORM models (one module per domain area)
    garden.py        Garden, Location, WateringZone
    plants.py        PlantSpecies, PlantCareProfile, PlantInstance, Observation
    containers.py    Container
    devices.py       Device, Actuator
    sensors.py       Sensor, SensorReading
    watering.py      WateringEvent
    automation.py    AutomationRule, AutomationDecision
    plantdata.py     PlantDataSource, PlantDataImport
  schemas/      Pydantic request/response models
  routers/      FastAPI routers (one per resource, mounted under /api)
  services/     business logic (watering validation, automation, imports)
  db/           engine/session, later the Alembic env
  core/         config, security, dependencies
```

---

## Models

Field lists below reflect the columns and key constraints in `01_schema.sql`.

### Accounts, access and settings

```text
app_user                 display_name · email (UNIQUE) · password_hash · role (admin | user)
                         is_active · is_superuser · is_verified · last_login_at
garden_member            garden_id + user_id (PK) · role (owner | editor | viewer)
invite                   email · role · token (UNIQUE) · status · invited_by
                         accepted_user_id · expires_at · accepted_at
                         -- one pending invite per email
notification_preference  user_id (UNIQUE) · one boolean per notification type
instance_setting         single row · server_name
```

`app_user.role` covers the whole instance (managing users and invites).
`garden_member.role` decides what a user may do in one garden.

---

### Garden

Represents one garden, balcony, greenhouse, or indoor growing area.

```text
id            uuid PK
name          text NOT NULL
garden_type   text
description   text
latitude      double precision   CHECK -90..90
longitude     double precision   CHECK -180..180
timezone      text NOT NULL DEFAULT 'UTC'   -- IANA name
weather_location text                        -- place name; falls back to the timezone city
created_at    timestamptz
updated_at    timestamptz
```

---

### Location

Optional sub-location inside a garden.

```text
id            uuid PK
garden_id     uuid FK -> garden(id) ON DELETE CASCADE, NOT NULL
name          text NOT NULL
description   text
location_type text   CHECK in enum
sun_exposure  text
notes         text
created_at    timestamptz
updated_at    timestamptz
```

Example location types:

```text
balcony · raised_bed · greenhouse · indoor_windowsill · outdoor_bed · terrace
```

---

### PlantSpecies

General plant species/type data.

```text
id            uuid PK
common_name   text NOT NULL
latin_name    text
family        text
category      text   CHECK in enum
notes         text
image_url     text
trefle_id     integer   -- source id when imported from Trefle
created_at    timestamptz
updated_at    timestamptz
```

Example categories:

```text
herb · vegetable · fruit · flower · houseplant · shrub · tree · succulent · other
```

Attributes such as edible or perennial are tags, linked through
`plant_species_tag` (`plant_species_id` + `plant_tag_id`, PK):

```text
plant_tag: id · name (UNIQUE) · tag_group · color · is_system
```

---

### PlantCareProfile

Care requirements for a plant species. Editable manually even if imported from
an API. One profile per species (`plant_species_id` is `UNIQUE`).

```text
id                        uuid PK
plant_species_id          uuid FK -> plant_species(id) ON DELETE CASCADE, UNIQUE, NOT NULL
sun_requirement           text  CHECK in enum
water_requirement         text  CHECK in enum
soil_moisture_preference  text  CHECK in enum
soil_type                 text
ph_min                    double precision  CHECK 0..14
ph_max                    double precision  CHECK 0..14
temperature_min_c         double precision
temperature_max_c         double precision
frost_tolerant            boolean
growth_rate               text  CHECK in enum
mature_height_cm          integer  CHECK >= 0
mature_spread_cm          integer  CHECK >= 0
spacing_cm                integer  CHECK >= 0
fertilizing_notes         text
pruning_notes             text
harvest_notes             text
care_notes                text
source_name               text
source_url                text
source_confidence         text
created_at                timestamptz
updated_at                timestamptz
-- table CHECKs: ph_min <= ph_max ; temperature_min_c <= temperature_max_c
```

Recommended enums:

```text
sun_requirement:          full_sun · partial_sun · partial_shade · shade · unknown
water_requirement:        low · medium · high · unknown
soil_moisture_preference: dry · slightly_dry · moderate · moist · wet · unknown
growth_rate:              slow · medium · fast · unknown
```

Important: store this as guidance, not absolute truth.

---

### SoilMix

A potting mix that belongs to a garden. Names are unique within the garden.

```text
id              uuid PK
garden_id       uuid FK -> garden(id) ON DELETE CASCADE, NOT NULL
name            text NOT NULL
description     text
components      text      -- legacy, replaced by composition
category        text  CHECK custom | store_bought | amended
brand           text
product_url     text
composition     jsonb NOT NULL DEFAULT '[]'   -- [{ "name": "...", "percent": 0-100 }]
drainage        text  CHECK low | medium | high | very_high
water_retention text  CHECK low | medium | high | unknown
ph_min          double precision  CHECK 0..14
ph_max          double precision  CHECK 0..14
is_default      boolean NOT NULL DEFAULT false
notes           text
created_at      timestamptz
updated_at      timestamptz
-- UNIQUE (garden_id, name) ; table CHECK: ph_min <= ph_max
```

---

### Container

A pot, planter, bed, balcony box, greenhouse bed, or raised bed.

```text
id               uuid PK
garden_id        uuid FK -> garden(id) ON DELETE CASCADE, NOT NULL
location_id      uuid FK -> location(id) ON DELETE SET NULL
watering_zone_id uuid FK -> watering_zone(id) ON DELETE SET NULL
soil_mix_id      uuid FK -> soil_mix(id) ON DELETE SET NULL
name             text NOT NULL
container_type   text  CHECK in enum
material         text
volume_liters    double precision  CHECK >= 0
length_cm        double precision  CHECK >= 0
width_cm         double precision  CHECK >= 0
height_cm        double precision  CHECK >= 0
has_drainage     boolean
notes            text
created_at       timestamptz
updated_at       timestamptz
```

Example container types:

```text
pot · balcony_box · raised_bed · greenhouse_bed · outdoor_bed · indoor_pot · hydroponic_container · other
```

---

### PlantInstance

An actual plant you own.

```text
id                     uuid PK
garden_id              uuid FK -> garden(id) ON DELETE CASCADE, NOT NULL
plant_species_id       uuid FK -> plant_species(id) ON DELETE RESTRICT, NOT NULL
container_id           uuid FK -> container(id) ON DELETE SET NULL
name                   text
status                 text NOT NULL DEFAULT 'planned'  CHECK in enum
planted_at             date
germinated_at          date
transplanted_at        date
expected_harvest_start date
expected_harvest_end   date
quantity               integer NOT NULL DEFAULT 1  CHECK >= 0
health_status          text NOT NULL DEFAULT 'unknown'  CHECK in enum
notes                  text
created_at             timestamptz
updated_at             timestamptz
```

Recommended statuses:

```text
planned · seeded · germinating · growing · flowering · fruiting · harvested · dormant · dead · removed
```

Recommended health statuses:

```text
unknown · excellent · good · stressed · sick · dying · dead
```

---

### WateringZone

A physical irrigation area controlled by one or more actuators.

```text
id          uuid PK
garden_id   uuid FK -> garden(id) ON DELETE CASCADE, NOT NULL
device_id   uuid FK -> device(id) ON DELETE SET NULL
name        text NOT NULL
description text
zone_number integer
target_moisture_min_percent   double precision  CHECK 0..100
target_moisture_max_percent   double precision  CHECK 0..100
max_watering_duration_seconds integer  CHECK > 0
max_daily_watering_seconds    integer  CHECK >= 0
cooldown_seconds              integer  CHECK >= 0
auto_watering_enabled boolean NOT NULL DEFAULT false   -- fail-safe: off
is_active             boolean NOT NULL DEFAULT true
created_at  timestamptz
updated_at  timestamptz
-- table CHECK: target_moisture_min_percent <= target_moisture_max_percent
-- UNIQUE (garden_id, zone_number)
```

Safety note: even if the server sends a longer command, the device firmware must
enforce its own hard maximum.

---

### Device

A physical controller, usually ESP32.

```text
id               uuid PK
name             text NOT NULL
device_uid       text NOT NULL UNIQUE   -- stable hardware identifier
device_type      text
firmware_version text
status           text NOT NULL DEFAULT 'offline'  CHECK in enum
last_seen_at     timestamptz
ip_address       inet
mac_address      macaddr
mqtt_username    text UNIQUE
location_notes   text
is_active        boolean NOT NULL DEFAULT true
created_at       timestamptz
updated_at       timestamptz
```

Recommended device statuses:

```text
unknown · online · offline · error · maintenance
```

---

### Sensor

A sensor connected to a device.

```text
id              uuid PK
device_id       uuid FK -> device(id) ON DELETE CASCADE, NOT NULL
watering_zone_id uuid FK -> watering_zone(id) ON DELETE SET NULL
name            text NOT NULL
sensor_uid      text UNIQUE
sensor_type     text NOT NULL  CHECK in enum
unit            text
gpio_pin        integer
i2c_address     text            -- e.g. '0x48'
calibration_min_raw double precision
calibration_max_raw double precision
calibration_dry_raw double precision
calibration_wet_raw double precision
last_value      double precision
last_seen_at    timestamptz
is_active       boolean NOT NULL DEFAULT true
created_at      timestamptz
updated_at      timestamptz
```

Recommended sensor types:

```text
soil_moisture · light_lux · air_temperature · air_humidity · soil_temperature
water_flow · water_level · battery_voltage · valve_state · pump_state · leak_detected
```

For soil moisture, raw values should be stored or at least calibratable because
each sensor behaves differently.

---

### SensorReading

Historical sensor value. Append-only (no `updated_at`).

```text
id              uuid PK
sensor_id       uuid FK -> sensor(id) ON DELETE CASCADE, NOT NULL
device_id       uuid FK -> device(id) ON DELETE SET NULL          -- denormalised
watering_zone_id uuid FK -> watering_zone(id) ON DELETE SET NULL  -- denormalised
"timestamp"     timestamptz NOT NULL DEFAULT now()   -- quoted: timestamp is a keyword
value           double precision
raw_value       double precision
unit            text
quality         text NOT NULL DEFAULT 'good'  CHECK in enum
metadata_json   jsonb
created_at      timestamptz
```

`device_id` and `watering_zone_id` are denormalised copies for fast filtering;
they `SET NULL` on parent delete while the reading itself is kept.

Recommended quality values:

```text
good · estimated · invalid · out_of_range · sensor_error
```

Index recommendations (implemented):

```text
(sensor_id, timestamp DESC)
(watering_zone_id, timestamp DESC)
(device_id, timestamp DESC)
```

For MVP, normal PostgreSQL is enough. Later this table can become a TimescaleDB
hypertable on `timestamp`.

> Note: the column is named `timestamp` to match the original spec. `timestamp`
> is a non-reserved keyword in PostgreSQL, so it works as a column name but must
> be quoted (`"timestamp"`) in DDL and some queries. If you'd rather avoid the
> footgun, rename it to `measured_at` here and in the ORM.

---

### Actuator

A controllable output such as a valve or pump.

```text
id              uuid PK
device_id       uuid FK -> device(id) ON DELETE CASCADE, NOT NULL
watering_zone_id uuid FK -> watering_zone(id) ON DELETE SET NULL
name            text NOT NULL
actuator_type   text NOT NULL  CHECK in enum
gpio_pin        integer
normally_closed boolean NOT NULL DEFAULT true   -- fail-safe wiring default
max_runtime_seconds integer  CHECK > 0
status          text NOT NULL DEFAULT 'unknown'  CHECK in enum
last_activated_at timestamptz
is_active       boolean NOT NULL DEFAULT true
created_at      timestamptz
updated_at      timestamptz
```

Recommended actuator types:

```text
valve · pump · relay · mosfet · motorized_ball_valve
```

Recommended statuses:

```text
unknown · on · off · error · disabled
```

---

### WateringEvent

Logs watering actions. Append-only (no `updated_at`).

```text
id              uuid PK
watering_zone_id uuid FK -> watering_zone(id) ON DELETE CASCADE, NOT NULL
device_id       uuid FK -> device(id) ON DELETE SET NULL
trigger_type    text NOT NULL  CHECK in enum
status          text NOT NULL  CHECK in enum
requested_duration_seconds integer  CHECK >= 0
actual_duration_seconds    integer  CHECK >= 0
estimated_liters double precision  CHECK >= 0
flow_pulses     integer  CHECK >= 0
started_at      timestamptz
ended_at        timestamptz
reason          text
error_message   text
command_id      text UNIQUE        -- idempotency key shared with the device
created_by      text
created_at      timestamptz
```

Recommended trigger types:

```text
manual · automatic · schedule · device_failsafe · test
```

Recommended statuses:

```text
requested · accepted · rejected · running · completed · failed · cancelled · skipped
```

---

## Foreign keys & delete behavior

The guiding rule: cascade from an owner to its config; keep history and real
records when a parent is removed.

```text
garden_member.garden_id       -> garden            CASCADE
garden_member.user_id         -> app_user          CASCADE
notification_preference.user_id -> app_user        CASCADE
invite.invited_by             -> app_user          SET NULL
invite.accepted_user_id       -> app_user          SET NULL
location.garden_id            -> garden            CASCADE
soil_mix.garden_id            -> garden            CASCADE
plant_species_tag.*           -> plant_species, plant_tag  CASCADE
container.garden_id           -> garden            CASCADE
container.location_id         -> location          SET NULL
container.watering_zone_id    -> watering_zone     SET NULL
container.soil_mix_id         -> soil_mix          SET NULL
plant_instance.garden_id      -> garden            CASCADE
plant_care_profile.species    -> plant_species     CASCADE  (UNIQUE)
plant_instance.species        -> plant_species     RESTRICT (protect real plants)
plant_instance.container_id   -> container         SET NULL (keep the plant)
watering_zone.garden_id       -> garden            CASCADE
watering_zone.device_id       -> device            SET NULL
sensor.device_id              -> device            CASCADE
sensor.watering_zone_id       -> watering_zone     SET NULL
sensor_reading.sensor_id      -> sensor            CASCADE
sensor_reading.device_id      -> device            SET NULL
sensor_reading.watering_zone_id -> watering_zone   SET NULL
actuator.device_id            -> device            CASCADE
actuator.watering_zone_id     -> watering_zone     SET NULL
watering_event.watering_zone_id -> watering_zone   CASCADE
watering_event.device_id      -> device            SET NULL
```

If you want to preserve `sensor_reading` / `watering_event` history even when a
sensor or zone is deleted, change those `CASCADE`s to `RESTRICT`.

---

## MVP model list

For the first working version, implement only these (all present in
`01_schema.sql`):

```text
AppUser · GardenMember · Invite · NotificationPreference · InstanceSetting
Garden · Location · PlantSpecies · PlantTag · PlantCareProfile · SoilMix
Container · PlantInstance
WateringZone · Device · Sensor · SensorReading · Actuator · WateringEvent
```

Add these later (as Alembic migrations):

```text
AutomationRule · AutomationDecision · Observation
PlantDataSource · PlantDataImport
Notifications (the preferences table exists, sending does not)
```

---

## Deferred models

These are part of the target model (shown in the ERDs) but are not in the MVP
schema. Field definitions are kept here as the design reference for the
migrations that will introduce them.

### AutomationRule

```text
id · watering_zone_id · name · is_enabled · priority
moisture_threshold_percent · water_duration_seconds · minimum_cooldown_seconds
allowed_start_time (time) · allowed_end_time (time)
skip_if_rain_forecast_mm · forecast_window_hours · max_daily_watering_seconds
created_at · updated_at
```

Keep automation simple at first. Prefer explicit rules over AI/ML.

### AutomationDecision

```text
id · automation_rule_id · watering_zone_id · timestamp
decision (water | skip | blocked | error) · reason · input_snapshot_json
created_at
```

Example: `decision: skip, reason: Rain forecast 4.2 mm within next 8 hours`.

### Observation

```text
id · plant_instance_id · container_id · observation_type · title · notes
observed_at · photo · created_at · updated_at
```

Observation types: `general · health · growth · pest · disease · flowering ·
fruiting · harvest · pruning · fertilizing · photo`.

### PlantDataSource

```text
id · name · base_url · api_url · requires_api_key · terms_url · notes · is_active
created_at · updated_at
```

Examples: OpenFarm, Perenual, Open PlantBook, Wikidata, GBIF, Trefle.

### PlantDataImport

```text
id · plant_species_id · source_id · external_id · source_url
raw_data_json · mapped_data_json · status · imported_at · approved_at · notes
```

Statuses: `imported · reviewed · approved · rejected · superseded`.

Guiding principle: external data should *suggest* values; locally approved data
is the source of truth.

---

## Safety-related constraints

The **server** validates watering commands:

```text
requested_duration_seconds <= zone.max_watering_duration_seconds
zone.auto_watering_enabled == true   (for automatic commands)
zone.is_active == true
device.status == online
last watering older than cooldown
max daily watering not exceeded
```

The **firmware** must independently validate:

```text
command is for this device
command is not expired
zone exists locally
requested duration <= local hard maximum
water level is safe, if available
pump/valve is not already running incorrectly
emergency stop is not active
```

Do not rely only on server-side validation. The schema reinforces this with
`auto_watering_enabled` defaulting to `false` and `actuator.normally_closed`
defaulting to `true`.

---

## Initial API surface & admin

FastAPI has no built-in admin (unlike Django). The MVP surface is:

- **CRUD routers** under `/api` for: plant species, care profiles, containers,
  plant instances, watering zones, devices, sensors, actuators. Sensor readings
  and watering events are **read-only** (append-only logs).
- **Auto-generated OpenAPI docs** at `/docs` (Swagger UI) and `/redoc` — these
  are the primary "admin" surface for the MVP.
- An optional lightweight admin UI can be added later with **sqladmin**
  (SQLAlchemy admin for Starlette/FastAPI) if a point-and-click backend is wanted
  before the Vue app covers it.

Useful list filters to expose in the API:

```text
PlantInstance:  status · health_status · species · container
SensorReading:  sensor · watering_zone · timestamp range
WateringEvent:  zone · trigger_type · status · started_at range
```

---

## Notes for future improvements

```text
- weather forecast cache from Open-Meteo
- fertilizer tracking
- pest/disease tracking
- plant compatibility warnings for mixed containers
- QR codes for pots
- mobile-friendly dashboard
- photo timeline
- harvest tracking
- seed inventory
- backup/export of all data
- Prometheus/Grafana monitoring
- TimescaleDB for large sensor history
- least-privilege application DB role (separate from the superuser) at hardening
```
